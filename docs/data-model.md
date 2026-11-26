# Data Model

Storage is **files + DuckDB** (no database server). JSONL for human-readable per-item records, Parquet for analysis tables, PNG for images (content-addressed). All JSON is UTF-8, `sort_keys=True`, compact separators. `schema_version = "1.0"` is in every record.

## 1. Entities

| Entity | File / table | One line |
|---|---|---|
| `SceneSpec` | `scenes.jsonl` | Truth for one scene or scene variant (see `generator-spec.md` §2) |
| `RenderMeta` | `render_meta/<sha>.json` | Facts about one rendered image |
| `Item` | `items.jsonl` | One question on one image, with gold, evidence, gates |
| `Rejection` | `rejections.jsonl` | A scene/item dropped by a gate |
| `Manifest` | `MANIFEST.json` | Hash of every build file; build config |
| `GateSummary` | `gates/summary.json` | Funnel counts and build-level gate results |
| `BaselineResult` | `baselines/<Bxx>.json` | Per-skill/band accuracy for a baseline |
| `Response` | `runs/<run_id>/responses.jsonl` | One model call (raw + parsed) |
| `Score` | `runs/<run_id>/scores.parquet` | One scored response |
| `ProbeResult` | `runs/<run_id>p/probe.jsonl` | Graph-extraction probe output and F1 |
| `AuditRecord` | `audit/*.csv`, `audit/summary.json` | Human audit rows and statistics |
| `RunConfig` | `runs/<run_id>/run_config.json` | Models, prompts, sample, budget, commit |

## 2. Build directory layout

```
data/builds/b0007-t1/
├─ MANIFEST.json
├─ build_config.json            # base_seed, n, tier, knob config, generator_version
├─ scenes.jsonl                 # SceneSpec per line (base + variants)
├─ items.jsonl                  # Item per line
├─ rejections.jsonl
├─ images/<sha256[:2]>/<sha256>.png          # presentation images, content-addressed
├─ idbuf/<sha256[:2]>/<sha256>.png           # ID-buffer + flags (…_flags.png)
├─ overlays/<item_id>.png                    # evidence overlay (true route, evidence boxes)
├─ render_meta/<image_sha256>.json
├─ gates/summary.json
├─ baselines/B01_blind.json … B08_random.json
└─ audit/                       # sheet_<auditor>.csv, responses_<auditor>.csv, adjudication.csv, summary.json
data/runs/r001/
├─ run_config.json  responses.jsonl  scores.parquet  summary.json
data/cache/llm_cache.sqlite
```

## 3. `Item` schema

| Field | Type | Constraints / notes |
|---|---|---|
| `schema_version` | str | `"1.0"` |
| `item_id` | str | `{scene_id}-q{NN}-{variant}`; unique; regex `^[a-z0-9_\-]{1,96}$` |
| `group_id` | str | `{scene_id}-q{NN}` |
| `scene_id` | str | FK → `scenes.jsonl.scene_id` (variant scene id for twins) |
| `parent_scene_id` | str\|null | base scene for twins |
| `build_id`, `base_seed`, `index` | str, int, int | |
| `family` | enum | `evac`\|`gauge` |
| `skill_id` | enum | `sk01_reachability`…`sk12_route_verify` |
| `variant` | enum | `orig`\|`flip`\|`dist`\|`abl`\|`abl_ctrl` |
| `persona` | enum | `default`\|`wheelchair` |
| `question_text` | str | rendered paraphrase |
| `answer_type` | enum | `choice`\|`yes_no`\|`number`\|`set`\|`route` |
| `options` | list[str]\|null | required for `choice`/`yes_no`; includes `ANS_CBD` (and `ANS_NO_EXIT` for exit questions); shuffled order as shown to models |
| `answer` | str\|float\|list[str] | gold |
| `answer_aux` | object | `{"optimal_length_m": 41.5}`, `{"tolerance_abs_m":1.0,"tolerance_rel":0.05}`, `{"route_gold":["Room 7","Corridor C1","Exit B"]}` |
| `image_path`, `image_sha256` | str | relative path; SHA-256 of PNG bytes |
| `idbuf_path` | str | |
| `overlay_path` | str | evidence overlay |
| `difficulty` | object | `{"score":0.58,"band":"medium","knobs":{…}}` |
| `evidence` | object | `{"elements":["D05","R05","D11"],"min_visibility":0.97}` |
| `oracle` | object | `{"o1_answer":…,"o2_answer":…,"agree":true,"o1_version":"…","o2_version":"…","o2_status":"implemented"}` |
| `gates` | object | `{"G03_margin":{"passed":true,"value":4.5,"threshold":2.0}, …}` |
| `shortcut` | object | `{"euclid_nearest":"Exit A","euclid_differs":true,"first_option":"Exit C","last_option":"Cannot be determined","majority_class":"Exit B"}` |
| `severity_rule` | str | key in `configs/severity.yaml` |
| `twins` | object | `{"flip":"…-flip","dist":"…-dist","abl":"…-abl","abl_ctrl":"…-abl_ctrl"}` (null if missing) |
| `variants_missing` | list[str] | variants that could not be built |
| `tier`, `audited` | int, bool | `audited=false` if any Tier-2 knob is on |
| `generator_version`, `render_version` | str | git short hash / semver |

**Sample record (`sk06`, `orig`):**

```json
{"schema_version":"1.0","item_id":"evac-s0007-n0042-q01-orig","group_id":"evac-s0007-n0042-q01",
 "scene_id":"evac-s0007-n0042","parent_scene_id":null,"build_id":"b0007-t1","base_seed":7,"index":42,
 "family":"evac","skill_id":"sk06_persona_route","variant":"orig","persona":"wheelchair",
 "question_text":"A wheelchair user is at 'You are here'. They cannot use stairs or exits marked Steps. Which exit should they use?",
 "answer_type":"choice","options":["Exit C","Cannot be determined","Exit A","No exit is reachable","Exit B"],
 "answer":"Exit B","answer_aux":{"optimal_length_m":38.5},
 "image_path":"images/3f/3fa9…c1.png","image_sha256":"3fa9…c1","idbuf_path":"idbuf/3f/3fa9…c1.png","overlay_path":"overlays/evac-s0007-n0042-q01-orig.png",
 "difficulty":{"score":0.57,"band":"medium","knobs":{"n_rooms":14,"loop_density":0.3,"clutter":1,"degradation":0,"label_density":1}},
 "evidence":{"elements":["D04","D09","D17","R03"],"min_visibility":0.96},
 "oracle":{"o1_answer":"Exit B","o2_answer":"Exit B","agree":true,"o1_version":"a1b2c3d","o2_version":"e4f5a6b","o2_status":"implemented"},
 "gates":{"G03_margin":{"passed":true,"value":6.5,"threshold":3.85}},
 "shortcut":{"euclid_nearest":"Exit A","euclid_differs":true,"first_option":"Exit C","last_option":"Exit B","majority_class":"Exit B"},
 "severity_rule":"exit_choice","twins":{"flip":"evac-s0007-n0042-q01-flip","dist":"evac-s0007-n0042-q01-dist","abl":"evac-s0007-n0042-q01-abl","abl_ctrl":"evac-s0007-n0042-q01-abl_ctrl"},
 "variants_missing":[],"tier":1,"audited":true,"generator_version":"a1b2c3d","render_version":"1.0"}
```

**Sample record (`sk04`, set):** `answer_type:"set"`, `options:null`, `answer:["Room 3","Store 2"]`, `question_text:"List every room (not marked with fire) from which no exit can be reached."`.
**Sample record (`abl`):** same group, `variant:"abl"`, `answer:"Cannot be determined"`, `evidence.elements` includes the patched door id, `oracle.o1_answer` and `o2_answer` both `"Cannot be determined"`.

## 4. `Response` and `Score`

**`Response`** (`responses.jsonl`):

| Field | Type | Notes |
|---|---|---|
| `run_id`, `item_id`, `model_id`, `provider` | str | |
| `prompt_variant` | enum `p1`\|`p2`\|`p3` | |
| `cache_key` | str | `sha256(model_id|prompt_variant|system_sha|user_sha|image_sha256|params)` |
| `raw_text` | str | verbatim |
| `parsed` | object\|null | `{"answer":…,"confidence":0.8}` after validation |
| `parse_ok`, `format_failure` | bool | `format_failure` after one structured retry |
| `latency_ms`, `input_tokens`, `output_tokens` | int | |
| `cost_usd` | float\|null | from `configs/models.yaml` pricing; null if unknown |
| `retries`, `error`, `ts`, `source` | int, str\|null, ISO ts, `live`\|`cache`\|`replay` | |

**`Score`** (`scores.parquet`): `run_id, item_id, model_id, prompt_variant, correct (bool), score_value (float), severity (critical|major|minor|null), failure_modes (list[str]), abstained (bool), confidence (float|null), skill_id, variant, band, persona, group_id`.

**`ProbeResult`:** `{"run_id","item_id","model_id","pred_edges":[["Room 1","Corridor C1"]],"pred_blocked":[…],"pred_exits":[{"label":"A","attached_to":"Corridor C1","blocked":false}],"edge_f1":0.91,"blocked_f1":0.5,"exit_f1":1.0,"graph_exact":false}`.

## 5. DuckDB schema (built by `analysis/duck.py` into `reports/analysis.duckdb`)

Tables: `items(...)` (flattened Item columns: `difficulty_score, band, n_rooms, loop_density, clutter, degradation, label_density, euclid_differs, tier, audited`), `scores(...)`, `responses(...)`, `probe(...)`, `rejections(...)`, `gates(...)`.
Views: `v_group_variants` (one row per `group_id` with columns per variant correctness per model), `v_quartet` (complete groups only), `v_persona_pairs` (matched `sk02` vs `sk06` on the same `scene_id`), `v_funnel`.

**Query patterns served:** accuracy by `(model, skill, band)`; GLM input (`correct ~ difficulty_score + clutter + loop_density + …` clustered by `scene_id`); quartet and abstention matrices; failure-mode counts; funnel.
**Indexing:** DuckDB columnar scans suffice; Parquet files are **sorted by `(skill_id, band, item_id)`**; no secondary indexes. In JSONL, a sidecar `items.index.json` maps `item_id → byte offset` for the API.

## 6. Validation rules (enforced by pydantic validators + `G01`/`verify`)

1. Unique `item_id`; every `item.scene_id` exists in `scenes.jsonl`; every `image_sha256` file exists and its hash matches.
2. `options` contains `answer` for `choice`/`yes_no`; contains `ANS_CBD` always; contains `ANS_NO_EXIT` iff the skill is an exit-choice skill.
3. `answer_type` matches the skill's declared type.
4. `abl` ⇒ `answer == ANS_CBD`; `dist`, `abl_ctrl` ⇒ `answer == orig.answer`; `flip` ⇒ `answer != orig.answer`.
5. `gates` contains an entry for every item-level gate; any `passed=false` ⇒ the item must not be in `items.jsonl`.
6. `audited` is `false` iff `knobs.degradation == 3` or `knobs.label_lang != "en"` or `knobs.style == "poster"`.
7. Floats are written with ≤3 decimals; lists that are sets (sorted) are stored sorted.

## 7. Sizes (final audited build `b0007-t1`)

~400 scenes → ~1,200 groups → ~5,000 items; ~0.8 GB PNG (content-addressed dedupes shared `orig` images); `items.jsonl` ≈ 25 MB. Not committed to git; `data/samples/` (~60 items, ~15 MB) is.

## 8. Schema evolution

- `schema_version` bumps on any field removal, rename or semantic change; additive optional fields do not bump the minor version.
- `core/schemas.py` contains `migrate_item_1_0_to_1_1`-style functions; `verify` refuses mixed versions in one build.
- During the event, schema changes require an announcement in the squad channel, a version bump and updates to this file **in the same PR**.
- Freeze: `SceneSpec` v1 and `Item` v1 freeze on **Fri 27 Nov (Day 5)**; later changes need the SQ8 lead's approval.

## 9. Assumptions

- `item_id` length ≤96 characters fits the regex used by the API.
- Content-addressed images mean twins that render identically share files (they should not, by `G11`, but identical `orig` renders across groups do).
