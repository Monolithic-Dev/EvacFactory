.PHONY: setup test lint demo verify generate eval probe report audit docker

SEED ?= 7
N ?= 500
MODEL ?=
RUN_ID ?= r001
BUILD_DIR ?= data/builds/b0007-t1

setup:
	uv sync --frozen
	uv run evacfactory --help >/dev/null
	uv run python scripts/check_env.py

test:
	uv run pytest -q -n auto

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy src/evacfactory/core
	uv run lint-imports

demo:
	uv run evacfactory serve --build data/samples --mode replay --port 8000

verify:
	uv run evacfactory build --seed $(SEED) --n $(N) --out /tmp/evac_verify
	uv run evacfactory verify --build /tmp/evac_verify

generate:
	uv run evacfactory build --seed $(SEED) --n $(N) --out $(BUILD_DIR)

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
