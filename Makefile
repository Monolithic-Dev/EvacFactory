.PHONY: setup test lint web demo verify generate eval probe report audit docker

SEED ?= 7
N ?= 500
MODEL ?=
RUN_ID ?= r001
BUILD_DIR ?= data/builds/b0007-t1

setup:
	uv sync --frozen --extra dev
	uv run evacfactory --help >/dev/null
	uv run python scripts/check_env.py

test:
	uv run --frozen --extra dev pytest -q -n 2

lint:
	uv run --frozen --extra dev ruff check .
	uv run --frozen --extra dev ruff format --check src tests scripts
	uv run --frozen --extra dev mypy src/evacfactory/core
	uv run --frozen --extra dev lint-imports

web:
	cd web && npm ci && npm run build

demo:
	test -f web/dist/index.html || $(MAKE) web
	uv run evacfactory serve --build data/samples --mode replay --port 8000

verify:
	uv run python -c "import tempfile, shutil, subprocess; d=tempfile.mkdtemp(); subprocess.check_call(['uv','run','evacfactory','build','--seed','$(SEED)','--n','$(N)','--tier','0','--out',d]); subprocess.check_call(['uv','run','evacfactory','verify','--build',d,'--strict']); shutil.rmtree(d, ignore_errors=True)"

generate:
	uv run evacfactory build --family evac --seed $(SEED) --n $(N) --tier 1 --out data/builds/b$(SEED)-t1

eval:
	uv run evacfactory eval --build $(BUILD_DIR) --models $(MODEL) --run-id $(RUN_ID)

probe:
	uv run evacfactory probe --build $(BUILD_DIR) --models $(MODEL) --run-id $(RUN_ID)p

report:
	uv run evacfactory analyze --runs data/runs/$(RUN_ID) --plan ANALYSIS_PLAN.md --out reports/
	uv run evacfactory card --build $(BUILD_DIR) --runs data/runs/$(RUN_ID) --out VALIDITY_CARD.md

audit:
	uv run evacfactory audit-sample --build $(BUILD_DIR) --n 120 --seed 99 --out $(BUILD_DIR)/audit

docker:
	docker build -t evac-factory:dev .
	docker run --rm evac-factory:dev evacfactory --help
