# Phase 1: Foundation & Contracts

## Plan at a glance (all phases)

**Calendar (re-based on Thu 26 Nov 2026; 9 build days; submit Fri 4 Dec; deadline Sun 6 Dec).** Phases overlap because squads run in parallel. "Share" = approximate share of total build effort.

| # | File | Phase | Goal | Window | Share |
|---|---|---|---|---|---|
| 1 | `phase-1-foundation.md` | Foundation & contracts | Repo, CI, Docker, schemas v0.9, configs, CLI skeleton | Thu 26 Nov | 6% |
| 2 | `phase-2-generator-renderer.md` | Scene generator & renderer (Tier 0) | Seeded `SceneSpec`; deterministic `cad` images | Thu 26 – Sat 28 Nov | 14% |
| 3 | `phase-3-questions-oracle1.md` | Questions & Oracle 1 (Tier 0 skills) | `sk01, sk02, sk04, sk06, sk07` with gold, quotas, decoys | Fri 27 – Sun 29 Nov | 12% |
| 4 | `phase-4-verification.md` | Independent verification | Oracle 2, gates G01–G09 + G12, baselines B03/B04/B08 | Fri 27 – Sun 29 Nov | 12% |
| 5 | `phase-5-harness-pilot.md` | Evaluation harness & pilot | Adapters, runner, cache, scoring; pilot Sun 29 Nov | Thu 26 – Sun 29 Nov | 8% |
| 6 | `phase-6-build-pipeline.md` | Build pipeline & Tier 0 freeze | `build` + `verify` end to end; `tier0-freeze` | Sun 29 – Mon 30 Nov | 6% |
| 7 | `phase-7-tier1.md` | Tier 1: twins, skills, styles, gates | Variants, `sk03,05,08–12`, G10/G11, B05–B07; generator code freeze | Mon 30 Nov – Tue 1 Dec | 12% |
| 8 | `phase-8-api-demo.md` | API & demo app | FastAPI, React app, door flip, replay bundle | Sat 28 Nov – Thu 3 Dec | 10% |
| 9 | `phase-9-audit-runs-analysis.md` | Audit, final runs & analysis | Frozen audit, final runs, stats, Validity Card | Tue 1 – Thu 3 Dec | 9% |
| 10 | `phase-10-gauge-plugin.md` | Reuse proof: gauge plugin (optional) | Second family through the same engine | Mon 30 Nov – Wed 2 Dec | 4% |
| 11 | `phase-11-hardening-submission.md` | Hardening, docs & submission | Clean-room, secrets, video, submit | Thu 3 – Fri 4 Dec | 7% |
| 12 | `phase-12-finalist-prep.md` | Finalist preparation (conditional) | Demo Day readiness if Top 10 | 15 – 20 Dec | post-submission |

**Key dates:** schemas v1.0 freeze Sun 29 Nov (evening) · Tier 0 freeze Mon 30 Nov (evening) · generator code freeze Tue 1 Dec (evening, tag `audit-freeze`) · audit + final runs Wed 2 Dec · Tier 1 freeze Wed 2 Dec (EOD) · submit Fri 4 Dec.

**Correction applied by this plan.** Earlier spec files assumed a Mon 23 Nov start (inferred from the registration countdown on the page). The current date is Thu 26 Nov, so the spec's `roadmap.md` §3 and several date mentions were re-based before this plan was written. Where a phase below differs from an older spec sentence, **this plan wins** and the spec file has been patched.

---

## Header

- **Goal (what "done" means):** `main` is protected and green in CI; `make setup && make test` pass; `evacfactory --help` lists all ten subcommands; contracts (`core/schemas.py`, `core/plugin.py`, `core/constants.py`, configs) exist as importable, tested code at schema `1.0` **draft (v0.9)**; the Hack2skill dashboard facts are recorded.
- **Squads:** all; **lead SQ8**. **Window:** Thu 26 Nov (~0.8 day). **Share:** 6%.
- **Preconditions:** the 16 spec files exist; a GitHub org/repo and every member's laptop with Docker, Python 3.11 and `uv` are available; no code exists yet.
- **Specs implemented:** `project-structure.md` §1–§3 and §4; `architecture.md` §3, §4, §8; `data-model.md` §3, §4, §6; `api-spec.md` §3–§5; `testing.md` §1; `distribution.md` §4, §8; `evaluation-harness.md` §3 (prompt files); `generator-spec.md` §2–§3 (schema fields); `roadmap.md` §1.

## Task breakdown

Squad tags in brackets. Test names are pytest node ids.

### A. People, access and rules (do first, ≤45 min)
1. **[SQ8] Register and confirm.** Every member registered on Hack2skill; the team has one dashboard login. Registration closes Sun 6 Dec; do it today.
2. **[SQ8 + one reader] Dashboard check.** Create `docs/rules.md` with these headings and the answer found for each (write "not stated" if absent): Track 1 repo released? · target models and release date · build-phase model access/credits for all teams · finalist-only credits · API keys in code (assumed **no**) · manual fixes to outputs (assumed **no**) · whether judges run the code · required submission fields and file limits · recorded demo allowed · finalist travel covered. **If any answer contradicts an assumption in `prd.md` §9,** edit `prd.md` and the affected spec file in the same PR and announce it.
3. **[SQ8] Workflow.** Create a squad channel; daily stand-up 10:00; one nightly-build owner per day (rotating). Open GitHub Project "EvacFactory" with one issue per task in this file's phase and the next (`scripts/make_issues.py` may read the task lists, optional).

### B. Repository and tooling
4. **[SQ8] Create repo `evac-factory`** with `main` protected (CI required, 1 review), squad branches `sqN/<topic>`, Conventional Commits, `.github/CODEOWNERS` mapping folders to squads per `roadmap.md` §2, and `.github/pull_request_template.md` with checkboxes: tests added · docs updated · schema bumped? · no secrets.
5. **[SQ8] `pyproject.toml`.** Python `>=3.11`; `[project.scripts] evacfactory = "evacfactory.cli:app"`; runtime deps (names only; versions come from `uv.lock`): `pydantic`, `numpy`, `scipy`, `shapely`, `networkx`, `pillow`, `imagehash`, `pytesseract`, `scikit-learn`, `pandas`, `pyarrow`, `duckdb`, `statsmodels`, `matplotlib`, `httpx`, `tenacity`, `aiolimiter`, `fastapi`, `uvicorn`, `typer`, `pyyaml`, `anthropic`, `openai`, `google-genai`; dev deps: `pytest`, `pytest-xdist`, `hypothesis`, `ruff`, `mypy`, `import-linter`, `pre-commit`. Run `uv lock`; commit `uv.lock`.
6. **[SQ8] Directory skeleton** exactly as `project-structure.md` §1 (every package folder with `__init__.py`), including `src/evacfactory/pipeline.py` and `src/evacfactory/api/models.py` (both added by this plan; `project-structure.md` already patched).
7. **[SQ8] `.gitignore`** (`data/builds/`, `data/runs/`, `data/cache/`, `data/logs/`, `.env`, `web/node_modules/`, `web/dist/`, `__pycache__/`), **`.env.example`** with empty `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_COMPAT_BASE_URL`, `OPENAI_COMPAT_API_KEY`, `EVACFACTORY_DATA_DIR=./data`, `EVACFACTORY_MODE=replay`, `EVACFACTORY_MAX_USD=0`.
8. **[SQ8] `.pre-commit-config.yaml`:** `ruff` (lint+format), `gitleaks` (protect staged), end-of-file/trailing whitespace.
9. **[SQ8] Fonts:** download Noto Sans Regular/Bold from the official Noto release into `assets/fonts/` with the SIL OFL licence text (`assets/fonts/OFL.txt`); record in `THIRD_PARTY.md` stub.

### C. Core contracts (the heart of this phase; **[SQ1 + SQ3 + SQ4 + SQ5] write together, one PR, reviewed by all four**)
10. **`src/evacfactory/core/constants.py`:** every constant in `project-structure.md` §3.4 with identical names: `CELL_M=0.5`, `MIN_ROOM_CELLS=6`, `MARGIN_ABS_M=2.0`, `MARGIN_REL=0.10`, `NUM_TOL_ABS_M=1.0`, `NUM_TOL_REL=0.05`, `O2_NUM_TOL_ABS_M=0.5`, `O2_NUM_TOL_REL=0.02`, `VIS_MIN=0.9`, `OCR_MAX_NLED=0.10`, `MIN_WALL_PX=2`, `MIN_DOOR_GAP_PX=8`, `PHASH_HAMMING_MAX=6`, `WL_ITER=3`, `FLIP_MAX_DIFF_FRAC=0.03`, `BALANCE_P_MIN=0.05`, `AUDIT_N=120`, `AUDITORS=3`, `DEFAULT_RES=1280`, `PUBLIC_SEED_MAX=9999`, `ANS_CBD="Cannot be determined"`, `ANS_NO_EXIT="No exit is reachable"`, `SEVERITY_WEIGHTS={"critical":1.0,"major":0.5,"minor":0.1}`, `BAND_EDGES=(0.33,0.66)`, `CORRIDOR_WIDTH_CELLS=(4,6)`, `DOOR_WIDTH_CELLS=(2,3)`, `ID_REGEX=r"^[a-z0-9_\-]{1,96}$"`.
11. **`src/evacfactory/core/schemas.py`:** pydantic v2 models and `StrEnum`s with **exact** names from the registry:
    - Enums: `Family`, `Variant`, `Persona`, `AnswerType`, `Band`, `Style`, `Severity`, `RoomKind`, `MarkerKind`, `SkillId` (12 values `sk01_reachability`…`sk12_route_verify`).
    - Scene: `Knobs`, `Grid`, `Wall`, `Room`, `Door`, `Marker`, `Edit`, `Patch`, `RenderConfig`, `SceneSpec` (fields exactly as `generator-spec.md` §2) plus method `SceneSpec.invariant_violations() -> list[str]` implementing the six invariants (rooms tile the footprint via an occupancy grid; doors on shared walls ≥1 cell from ends; unique labels; ≥1 exit; one start marker in an eligible room ≥2 cells from walls; hazard only on `room`/`lobby`; every non-corridor room has a door).
    - Items: `Evidence`, `OracleResult`, `Shortcut`, `Difficulty`, `Question`, `Gold`, `Item` (fields exactly as `data-model.md` §3) with validators for rules 2, 3, 4 and 6 of `data-model.md` §6.
    - Runs: `Response`, `Score`, `ProbeResult`, `Rejection`, `Manifest`, `GateResult` (`validation-gates.md` §1), `RenderMeta`/`RenderElement`/`LabelBox` (`generator-spec.md` §7).
    - `schema_version: Literal["1.0"]` default on every record; draft status tracked in `core/version.py::SCHEMA_STATUS = "v0.9-draft"`.
12. **`core/rng.py`:** `scene_seed(base_seed:int, index:int) -> int` (`int(sha256(f"{base_seed}:{index}").hexdigest()[:8],16)`); `@dataclass class Streams` with `layout, doors, hazards, labels, questions, render: np.random.Generator`; `make_streams(scene_seed:int) -> Streams` using `np.random.SeedSequence(scene_seed).spawn(6)` and `np.random.Generator(np.random.PCG64(child))`.
13. **`core/hashing.py`:** `canonical_json(obj) -> bytes` (`sort_keys=True`, separators `(",",":")`, UTF-8, floats rounded to 3 decimals via a pre-pass), `sha256_bytes(b)`, `sha256_file(path)`, `config_hash(obj) -> str` (`"sha256:"+hex`). **`core/io.py`:** `write_jsonl(path, records)` (atomic: write `*.tmp` then `os.replace`), `read_jsonl(path, model=None)`, `iter_jsonl(path)`, `ensure_dir(path)`.
14. **`core/config.py`:** `load_knobs_config(path) -> KnobsConfig`, `load_models_config(path) -> ModelsConfig`, `load_severity(path) -> SeverityConfig`, `load_legend_vocab(path) -> LegendVocab`; each validates with pydantic and raises `ConfigError` with the file and key.
15. **`core/plugin.py`:** the protocols verbatim from `api-spec.md` §4 (`Plugin`), `question-oracle-spec.md` §3 (`Skill`), `validation-gates.md` §1 (`Gate`, `GateContext`); plus `Oracle2` protocol (`solve(idbuf, flags, render_meta, question) -> Answer`) and `get_plugin(family:str) -> Plugin` reading a module-level `REGISTRY: dict[str, Callable[[], Plugin]]` (empty now; `families/evac/__init__.py` registers in Phase 2). **`core/version.py`:** `__version__="0.1.0"`, `git_short_hash() -> str` (uses `git rev-parse --short HEAD`, returns `"nogit"` on failure).
16. **`harness/adapters/base.py`:** `AdapterResult` and `ModelAdapter` protocol verbatim from `api-spec.md` §5 (no implementations yet).

### D. Configs (copy the specs, do not paraphrase)
17. `configs/knobs.default.yaml`: every knob, type, range, default and tier from `generator-spec.md` §3.
18. `configs/models.yaml`: template from `evaluation-harness.md` §2; all model ids `"<fill-after-dashboard-check>"`, prices `null`.
19. `configs/severity.yaml`: keys `exit_choice, reachability, distance, cutoff_set, bottleneck, minor_only, route` with the rules in `question-oracle-spec.md` §8.
20. `configs/legend_vocab.yaml`: legend ids and English text from `generator-spec.md` §5; `hi`/`ta` keys present but empty (Tier 2).
21. `configs/prompts/system.txt`, `p1.txt`, `p2.txt`, `p3.txt`, `probe_graph.txt`: verbatim from `evaluation-harness.md` §3.

### E. CLI, Make, Docker, CI
22. **`cli.py`:** `app = typer.Typer(no_args_is_help=True)` with the ten commands of `api-spec.md` §3 and **all options listed there**; bodies call `_not_implemented(cmd)` which prints `"<cmd>: not implemented yet"` and exits with code `1`. Exit-code constants `EXIT_OK=0, EXIT_GATE_FAIL=1, EXIT_BAD_ARGS=2, EXIT_BUDGET=3, EXIT_NO_CREDS=4` in `core/constants.py`.
23. **`Makefile`:** working `setup` (`uv sync --frozen && python -m evacfactory.cli --help >/dev/null && python scripts/check_env.py`), `test` (`uv run pytest -q -n auto`), `lint` (`ruff check . && ruff format --check . && mypy src/evacfactory/core && lint-imports`); other targets map to CLI per `api-spec.md` §3 (they may print "not implemented").
24. **`scripts/check_env.py`:** verifies Tesseract binary (`pytesseract.get_tesseract_version()`), fonts present, Pillow RAQM feature (warning only), writes a report; exits non-zero on missing Tesseract or fonts.
25. **`Dockerfile`:** `python:3.11-slim`; `apt-get install -y --no-install-recommends tesseract-ocr libraqm0 make git`; install `uv`; copy `pyproject.toml`, `uv.lock` → `uv sync --frozen`; copy source; `ENV EVACFACTORY_DATA_DIR=/app/data`; no entrypoint (commands are passed). `.dockerignore` excludes `data/builds`, `web/node_modules`, `.git`. **`docker-compose.yml`:** service `app` mounting `./data` (optional).
26. **CI `.github/workflows/ci.yml`** (stages in `distribution.md` §4): checkout → install `uv` → `uv sync --frozen` → `apt-get install tesseract-ocr` → `make lint` → `make test` → `gitleaks` action. **`nightly.yml`**: schedule 02:00 UTC; job stubs `fuzz`, `verify200`, `docker-cleanroom` (each `echo "stub"` now, filled in Phases 4, 6, 11). **`release.yml`**: on tag `v*`, build Docker image and upload artifact (stub).
27. **`pyproject.toml` import-linter contract** (`[tool.importlinter]`): `root_package = "evacfactory"`, `include_external_packages = true`; contract `oracle2-independence` of type `forbidden`: source `evacfactory.verify.oracle2`, forbidden `evacfactory.families.evac.oracle`, `evacfactory.families.evac.render`, `networkx`.

### F. Docs and stubs
28. Copy the 16 spec files into `docs/` (unchanged) and create `LIMITATIONS.md` (bullets from `roadmap.md`/`readme.md` limitations), `ANALYSIS_PLAN.md` (copy of `docs/analysis-plan.md`, marked DRAFT; committed final on Tue 1 Dec), `THIRD_PARTY.md` (table: library, licence, use), `VALIDITY_CARD.md` (placeholder "generated by `make report`").

### G. Unit tests for this phase (named)
- `tests/unit/test_constants.py::test_constants_match_registry` (values equal to those listed in step 10; `ANS_CBD`, `ANS_NO_EXIT` strings exact).
- `tests/unit/test_schemas.py::test_scene_roundtrip`, `::test_scene_invariants_detect_overlap`, `::test_scene_invariants_detect_door_off_wall`, `::test_item_options_must_contain_answer`, `::test_item_abl_requires_cbd`, `::test_audited_flag_rule`, `::test_enum_values_match_registry`.
- `tests/unit/test_rng.py::test_scene_seed_stable`, `::test_streams_independent` (drawing from `layout` does not change `doors`), `::test_streams_reproducible`.
- `tests/unit/test_hashing.py::test_canonical_json_stable_key_order`, `::test_float_rounding_3dp`.
- `tests/unit/test_io.py::test_write_jsonl_atomic`, `::test_read_jsonl_validates_model`.
- `tests/unit/test_config.py::test_knobs_default_valid`, `::test_models_yaml_placeholders_parse`, `::test_bad_range_raises_config_error`.
- `tests/e2e/test_cli_help.py::test_help_lists_ten_commands`, `::test_each_subcommand_help` (T-PLT-03).
- `tests/unit/test_import_contracts.py::test_oracle2_independence_contract_present` (runs `lint-imports` programmatically and also asserts the contract name exists).

## Real-world engineering concerns

- **Reproducibility:** `uv.lock` committed; Docker image uses `--frozen`; CI caches `uv` but never skips the lock check.
- **Atomic writes:** `write_jsonl` uses temp-file + `os.replace` so a crash never leaves half-written build files (matters for resume in Phase 5).
- **Secrets:** `.env` ignored; gitleaks in pre-commit **and** CI; keys never logged (adapters redact headers in Phase 5).
- **Schema discipline:** any change to `core/schemas.py` after today must update `docs/data-model.md` in the same PR (CI check added in Phase 11: `scripts/check_docs_sync.py`).
- **Determinism hazards:** canonical JSON and 3-decimal float rounding are decided here so later hashes are stable.
- **Cross-platform:** paths via `pathlib`; forbid absolute paths in records; macOS and Linux CI matrix for the determinism test added in Phase 6.

## Definition of done (objectively checkable)

- [ ] `main` has CI required; the latest CI run on `main` is green.
- [ ] `make setup && make test` pass on a clean clone on two different laptops.
- [ ] `uv run evacfactory --help` prints exactly these subcommands: `build, verify, eval, probe, analyze, card, audit-sample, audit-score, export-replay, serve`.
- [ ] `docker build -t evac-factory:dev .` succeeds and `docker run --rm evac-factory:dev evacfactory --help` exits 0.
- [ ] `python scripts/export_schemas.py` writes JSON Schemas to `docs/schemas/` for `SceneSpec`, `Item`, `Response`, `Score`, `RenderMeta`, `GateResult`.
- [ ] `docs/rules.md` has an answer (or "not stated") for all ten questions; `prd.md` updated if any assumption was wrong.
- [ ] All tests named in section G pass; `lint-imports` passes.
- [ ] Every squad confirms in the channel that it can `from evacfactory.core.schemas import SceneSpec, Item` and run `make test`.

## Risks and blockers

| Risk | Mitigation |
|---|---|
| Contract disagreement stalls squads | Single joint PR reviewed by SQ1/3/4/5; changes after merge need an announcement; freeze v1.0 on Sun 29 Nov, not today |
| Tesseract/RAQM install problems | `check_env.py` fails fast; Docker image is the reference; RAQM is Tier 2 only |
| CI too slow | `pytest -n auto`; cache `uv`; the nightly job holds the heavy work |
| Dashboard reveals a rule that breaks the plan (e.g., keys or manual-fix policy) | Record and adapt immediately; plan already assumes the strict option |
| Members lose time on tooling | Pair each non-SQ8 member with a laptop checklist in `README`; SQ8 on call |

## Time budget

6% of build effort, ~0.8 day (Thu 26 Nov). **Cut first if it runs long:** `docker-compose.yml`, `release.yml`, `scripts/make_issues.py`, `THIRD_PARTY.md` detail, the macOS CI matrix. **Never cut:** schemas, constants, RNG, hashing, CI, import-linter contract.

## Handoff

Later phases can assume: importable `evacfactory.core.*` (draft v0.9 contracts), loaded configs and prompts, a working CLI skeleton, green CI, Docker image, and recorded dashboard rules. **Tag:** `phase-1-done` on the merge commit of the contracts PR.

## Assumptions

- Dashboard answers may change an assumption; `docs/rules.md` is the source of truth afterwards.
- Function names not named in the specs (e.g. `make_streams`, `check_env.py`) are introduced here; later phases use them as written.
