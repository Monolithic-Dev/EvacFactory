# Project Structure and Canonical Registry

## 1. Repository layout

**Single monorepo** (`evac-factory/`). One lockfile, one CI, atomic changes across schemas and consumers. The React app lives in `web/` in the same repo so API types stay in sync.

```
evac-factory/
├─ pyproject.toml            # deps, ruff, mypy, import-linter contracts, entry point `evacfactory`
├─ uv.lock
├─ Makefile  Dockerfile  docker-compose.yml  .env.example  .gitignore  .pre-commit-config.yaml
├─ .github/workflows/        # ci.yml  nightly.yml  release.yml
├─ README.md  VALIDITY_CARD.md  LIMITATIONS.md  ANALYSIS_PLAN.md   # last three are committed deliverables
├─ docs/                     # the 16 spec files (this package)
├─ configs/
│  ├─ knobs.default.yaml     # defaults + ranges, per tier
│  ├─ models.yaml            # model ids, provider, pricing (filled after dashboard check)
│  ├─ severity.yaml          # severity rules per skill, weights
│  ├─ legend_vocab.yaml      # symbol vocabulary (id -> text per language)
│  └─ prompts/               # system.txt  p1.txt  p2.txt  p3.txt  probe_graph.txt
├─ assets/fonts/             # NotoSans-*.ttf (+ Devanagari, Tamil for Tier 2) + OFL licences
├─ src/evacfactory/
│  ├─ cli.py
│  ├─ core/                  # schemas.py plugin.py rng.py hashing.py io.py config.py constants.py version.py
│  ├─ families/
│  │  ├─ evac/
│  │  │  ├─ knobs.py  scene.py  archetypes.py  layout.py  doors.py  hazards.py  labels.py  markers.py
│  │  │  ├─ render/        # cad.py blueprint.py sketch.py symbols.py degrade.py overlay.py meta.py
│  │  │  ├─ questions/     # base.py paraphrase.py sk01_reachability.py … sk12_route_verify.py
│  │  │  ├─ oracle/        # graph.py persona.py possible_worlds.py verifier.py faulty_worlds.py
│  │  │  ├─ twins.py  edits.py  difficulty.py  sampler.py
│  │  ├─ gauge/            # same shape, minimal
│  │  └─ _template/        # copy-me skeleton for a new family
│  ├─ verify/
│  │  ├─ oracle2/          # idbuffer.py extract.py graph2.py solve2.py compare.py   (NO imports from families/evac/oracle|render)
│  │  ├─ gates/            # g01_schema.py … g12_determinism.py  registry.py
│  │  ├─ baselines/        # b01_blind.py … b08_random.py  learned.py
│  │  └─ audit/            # sample.py score.py
│  ├─ harness/             # adapters/(anthropic.py openai.py google.py openai_compat.py base.py)
│  │                       # prompts.py runner.py cache.py scoring.py probes.py budget.py replay.py
│  ├─ analysis/            # stats.py regression.py attribution.py shortcut_audit.py figures.py card.py duck.py
│  └─ api/                 # main.py deps.py errors.py routes/(scenes.py items.py edits.py models.py results.py card.py)
├─ web/                    # Vite app: src/(pages, components, api, types) + vite.config.ts
├─ tests/
│  ├─ unit/  property/  fuzz/  golden/  conformance/  e2e/
├─ data/
│  ├─ samples/             # committed: ~60 items + images + cached model responses for replay
│  ├─ builds/              # gitignored: b0007-t1/ …
│  ├─ runs/                # gitignored (summaries committed under reports/)
│  └─ cache/               # gitignored: llm_cache.sqlite
└─ reports/                # committed: figures, tables, run summaries used by the card
```

## 2. Naming conventions

| Thing | Convention | Example |
|---|---|---|
| Python modules / functions | `snake_case` | `possible_worlds.py` |
| Classes / Pydantic models | `PascalCase` | `SceneSpec`, `Item`, `GateResult` |
| Skills | `skNN_name` (two digits, lowercase) | `sk06_persona_route` |
| Gates | `GNN_name` | `G06_oracle_agree` |
| Baselines | `BNN_name` | `B03_euclid_nearest` |
| Squads | `SQn` | `SQ4` |
| IDs in specs | `R01`, `D01` (zero-padded, sequential) | rooms `R01…`, doors `D01…` |
| Scene id | `evac-s{base_seed:04d}-n{index:04d}` | `evac-s0007-n0042` |
| Group id | `{scene_id}-q{qidx:02d}` | `evac-s0007-n0042-q01` |
| Item id | `{group_id}-{variant}` | `evac-s0007-n0042-q01-orig` |
| Build id | `b{base_seed:04d}-t{tier}` | `b0007-t1` |
| Run id | `r{NNN}` (+ `p` suffix for probes) | `r001`, `r001p` |
| API paths | `/api/v1/<plural-noun>` kebab-case | `/api/v1/validity-card` |
| Git branches | `sqN/<topic>` | `sq4/oracle2-extract` |
| Commits | Conventional Commits | `feat(sq3): add sk07 hazard route` |

## 3. Canonical registry (single source of truth; every other file must match)

### 3.1 Enumerations

| Name | Values |
|---|---|
| `family` | `evac`, `gauge` |
| `variant` | `orig`, `flip`, `dist`, `abl`, `abl_ctrl` |
| `persona` | `default`, `wheelchair` |
| `answer_type` | `choice`, `yes_no`, `number`, `set`, `route` |
| `band` | `easy`, `medium`, `hard` |
| `style` | `cad` (T0), `blueprint` (T1), `sketch` (T1), `poster` (T2) |
| `degradation` | `0` none, `1` mild, `2` strong (both audited, T1), `3` poster (T2, unaudited) |
| `tier` | `0`, `1`, `2`; `audited: bool` (false if any Tier-2 knob is on) |
| `room.kind` | `room`, `corridor`, `lobby`, `stair`, `lift` |
| `marker.kind` | `you_are_here`, `extinguisher`, `assembly_point` |
| `hazard` | `fire` (room-level flag) |
| `severity` | `critical`, `major`, `minor` |
| Special answers | `ANS_CBD = "Cannot be determined"`, `ANS_NO_EXIT = "No exit is reachable"`, yes/no = `"Yes"`, `"No"` |

### 3.2 Skills

| `skill_id` | Type | Tier |
|---|---|---|
| `sk01_reachability` | yes_no | 0 |
| `sk02_nearest_exit` | choice | 0 |
| `sk03_distance` | number | 1 |
| `sk04_cutoff_set` | set | 0 |
| `sk05_bottleneck` | choice | 1 |
| `sk06_persona_route` | choice (persona `wheelchair`) | 0 |
| `sk07_hazard_route` | choice | 0 |
| `sk08_orientation` | choice | 1 |
| `sk09_legend_count` | number | 1 |
| `sk10_counterfactual` | choice | 1 |
| `sk11_second_nearest` | choice | 1 |
| `sk12_route_verify` | route | 1 |

Abstention is a **variant** (`abl`), not a skill. `abl` is supported for `sk01, sk02, sk06, sk07, sk10, sk11`.

### 3.3 Gates and baselines

`G01_schema, G02_precondition, G03_margin, G04_visibility, G05_ocr, G06_oracle_agree, G07_min_stroke, G08_balance, G09_dedup, G10_lexical_leak, G11_twin_validity, G12_determinism`
`B01_blind, B02_image_swap, B03_euclid_nearest, B04_majority_prior, B05_learned_text, B06_learned_meta, B07_learned_imagestats, B08_random`

### 3.4 Constants (`core/constants.py`)

| Constant | Value |
|---|---|
| `CELL_M` | 0.5 |
| `MIN_ROOM_CELLS` | 6 |
| `CORRIDOR_WIDTH_CELLS` | 4–6 |
| `DOOR_WIDTH_CELLS` | 2 or 3 (cosmetic) |
| `MARGIN_ABS_M`, `MARGIN_REL` | 2.0, 0.10 (best vs runner-up) |
| `NUM_TOL_ABS_M`, `NUM_TOL_REL` | 1.0, 0.05 (answer tolerance for `number` skill `sk03`) |
| `O2_NUM_TOL_ABS_M`, `O2_NUM_TOL_REL` | 0.5, 0.02 (oracle agreement) |
| `VIS_MIN` | 0.9 |
| `OCR_MAX_NLED` | 0.10 (normalised Levenshtein) |
| `MIN_WALL_PX`, `MIN_DOOR_GAP_PX` | 2, 8 (at 1024 px long side) |
| `PHASH_HAMMING_MAX`, `WL_ITER` | 6, 3 |
| `FLIP_MAX_DIFF_FRAC` | 0.03 |
| `BALANCE_P_MIN` | 0.05 |
| `AUDIT_N`, `AUDITORS` | 120, 3 |
| `DEFAULT_RES` | 1280 (long side, px) |
| `PUBLIC_SEED_MAX` | 9999 (private seeds ≥ 10000) |
| Severity weights | critical 1.0, major 0.5, minor 0.1 |
| Band thresholds | easy < 0.33 ≤ medium < 0.66 ≤ hard |

### 3.5 Commands, Make targets, env vars

- **CLI (`evacfactory`)**: `build`, `verify`, `eval`, `probe`, `analyze`, `card`, `audit-sample`, `audit-score`, `export-replay`, `serve`.
- **Make:** `setup`, `test`, `lint`, `demo`, `verify`, `generate`, `eval`, `probe`, `report`, `audit`, `docker`.
- **Env:** `EVACFACTORY_DATA_DIR`, `EVACFACTORY_MODE` (`live`|`replay`), `EVACFACTORY_MAX_USD`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_COMPAT_BASE_URL`, `OPENAI_COMPAT_API_KEY`.

## 4. "Where do I start?" (day-one orientation)

1. Read `prd.md` §5 and §7, then this file's registry.
2. `make setup && make test` (should pass on an empty skeleton), then `make verify SEED=1 N=5`.
3. Find your squad's folder in `roadmap.md` §2, read the matching spec (`generator-spec.md` for SQ1/SQ2; `question-oracle-spec.md` for SQ3; `validation-gates.md` for SQ4/SQ10; `evaluation-harness.md` for SQ5; `analysis-plan.md` for SQ6; `ux-flows.md` + `api-spec.md` for SQ7; `distribution.md` + `testing.md` for SQ8; `generator-spec.md` §10 for SQ9).
4. Never change a schema in `core/schemas.py` without bumping `schema_version` and announcing it in the squad channel (see `data-model.md` §8).
5. Run `make test` before every push; the nightly build must stay green.

## 5. Assumptions

- Python package name `evacfactory`; repo name `evac-factory`.
- `uv` is available on developer machines; fallback is `pip install -e .` from the lockfile export.
