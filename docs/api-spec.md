# Interfaces: CLI, HTTP API, Python Plugin and Adapter APIs

Owners: **SQ7** (HTTP API), **SQ8** (CLI and Make), **SQ5** (adapters), **SQ1/SQ9** (Plugin). All request/response bodies are pydantic models in `core/schemas.py` and `api/models.py`; JSON field names equal Python field names.

## 1. API style and auth

- **Style:** REST over HTTP/JSON (FastAPI). Chosen because the demo needs a handful of simple, cache-friendly calls; GraphQL/gRPC would add weight with no benefit.
- **Auth:** none for local/demo use. If exposed on a network, set `DEMO_TOKEN`; the API then requires `Authorization: Bearer <token>`. No user accounts.
- **Modes:** `EVACFACTORY_MODE=live` (can generate scenes and call models) or `replay` (serves precomputed builds/responses only).
- **Versioning:** path prefix `/api/v1`. Not versioned further for the hackathon; after it, breaking changes get `/api/v2` and a 3-month overlap.
- **Error format** (all non-2xx):
  ```json
  {"error":{"code":"invalid_id","message":"item id contains illegal characters","details":{"field":"item_id"}}}
  ```
  Codes: `invalid_id` (400), `invalid_knob` (422), `not_found` (404), `generation_failed` (500), `budget_exceeded` (402), `model_unavailable` (503), `rate_limited` (429), `mode_not_supported` (409).

## 2. HTTP endpoints

All paths are under `/api/v1`. `PublicItem` = `Item` without `answer`, `answer_aux`, `oracle`, `evidence.elements`, `shortcut`, `twins` values (gold hidden until revealed).

| Method & path | Purpose | Request | Success response |
|---|---|---|---|
| `GET /health` | Liveness and mode | – | `{"status":"ok","mode":"live","version":"1.0.0","commit":"a1b2c3d"}` |
| `GET /models` | Models available for `ask` | – | `[{"model_id":"…","provider":"…","live":true,"replay_items":1500}]` |
| `POST /scenes` | Generate a fresh group (live mode) | `{"seed":int?,"skill_id":str?,"persona":"default"\|"wheelchair"?,"band":"easy"\|"medium"\|"hard"?,"style":"cad"?,"knobs":{…}?,"variants":["orig","flip","dist","abl","abl_ctrl"]?}` | `201 {"scene_id":"…","group_id":"…","items":[PublicItem…],"render_meta_url":"…"}` |
| `GET /scenes/{scene_id}` | Scene spec (debug panel) | – | `SceneSpec` |
| `GET /scenes/{scene_id}/render-meta` | Pixel boxes for hit-testing doors | `?variant=orig` | `RenderMeta` |
| `GET /images/{image_sha256}.png` | Presentation image | – | PNG |
| `GET /items/{item_id}` | One item (public view) | `?reveal=true` returns full `Item` | `PublicItem` or `Item` |
| `GET /items/{item_id}/overlay` | Evidence overlay (true route, evidence boxes) | – | PNG |
| `GET /items/{item_id}/proof` | Gate results, oracle agreement, shortcut fields, baselines for this skill | – | `{"gates":{…},"oracle":{…},"shortcut":{…},"baselines":{…},"audit":{"in_sample":false}}` |
| `POST /items/{item_id}/ask` | Ask a model; score it | `{"model_id":"…","prompt_variant":"p1","mode":"auto"\|"live"\|"replay"}` | `AskResult` (below) |
| `POST /items/{item_id}/score` | Score a manual answer | `{"answer": <any>}` | `{"correct":bool,"score_value":float,"severity":…,"gold":…}` |
| `POST /edits` | Apply the door-flip or other edit (live) | `{"scene_id":"…","skill_id":"…","persona":"…","edit":{"type":"toggle_blocked","target_id":"D12"}}` | `201 {"scene_id":"evac-…-ed01","items":[PublicItem],"gold_changed":true,"oracle_agree":true}` |
| `GET /results/summary` | Aggregated results for charts | `?run_id=r001` | `{"models":[…],"by_skill_band":[{"model_id":"…","skill_id":"…","band":"…","n":150,"acc":0.62,"ci":[0.54,0.70]}],"gvs":{…},"safety":{…}}` |
| `GET /validity-card` | Card numbers | – | `validity_card.json` content |

**`AskResult`:**
```json
{"item_id":"evac-s0007-n0042-q01-orig","model_id":"…","prompt_variant":"p1","source":"replay",
 "parsed":{"answer":"Exit A","confidence":0.9},"parse_ok":true,"format_failure":false,
 "correct":false,"score_value":0.0,"severity":"critical","failure_modes":["FM_EUCLID"],
 "gold":"Exit B","latency_ms":412}
```

**Flow examples.**

*Generate + ask (live):*
```
POST /api/v1/scenes {"seed":7,"skill_id":"sk06_persona_route","band":"medium"}
→ 201 {"scene_id":"evac-s0007-n0042","group_id":"evac-s0007-n0042-q01","items":[…5 items…]}
POST /api/v1/items/evac-s0007-n0042-q01-orig/ask {"model_id":"<model>","prompt_variant":"p1","mode":"auto"}
→ 200 AskResult
```
*Door flip:*
```
POST /api/v1/edits {"scene_id":"evac-s0007-n0042","skill_id":"sk06_persona_route","persona":"wheelchair","edit":{"type":"toggle_blocked","target_id":"D12"}}
→ 201 {"scene_id":"evac-s0007-n0042-ed01","gold_changed":true,"items":[{"item_id":"…-ed01-q01-orig",…}]}
```
`mode:"auto"` uses cache/replay if present, otherwise live (if keys and budget allow), otherwise `model_unavailable`.

**Rate limits and safety:** `ask` live calls limited to 10/min per client; `EVACFACTORY_MAX_USD` is a global guard (`budget_exceeded`). IDs validated against `^[a-z0-9_\-]{1,96}$`; file serving only from `EVACFACTORY_DATA_DIR`; `Content-Type` fixed per route.

## 3. CLI (`evacfactory`, Typer)

| Command | Purpose | Key options |
|---|---|---|
| `build` | Generate scenes, questions, twins, render, run gates, write build dir | `--family evac` `--seed 7` `--n 400` `--tier 1` `--out data/builds/b0007-t1` `--workers 8` `--skills sk01,sk02` `--no-twins` `--config configs/knobs.default.yaml` |
| `verify` | Offline re-verification of a build | `--build <dir>` `--sample N` `--strict` |
| `eval` | Run models on items | `--build <dir>` `--models id1,id2` `--sample 1500` `--prompt p1` `--run-id r001` `--max-usd 100` `--resume` `--dry-run` (prints cost estimate and exits) |
| `probe` | Graph-extraction probe | `--build` `--models` `--sample 300` `--run-id r001p` |
| `analyze` | Tables and figures per `ANALYSIS_PLAN.md` | `--runs data/runs/r001,… --plan ANALYSIS_PLAN.md --out reports/` |
| `card` | Write the Validity Card | `--build` `--runs` `--out VALIDITY_CARD.md` |
| `audit-sample` | Draw the stratified audit sample | `--build` `--n 120` `--seed 99` `--out audit/` |
| `audit-score` | Score the audit and compute the defect bound | `--build` `--audit audit/` |
| `export-replay` | Static bundle for offline demo | `--build` `--runs` `--out demo/replay/` |
| `serve` | Run the API (and static web if built) | `--build` `--mode live\|replay` `--port 8000` |

Exit codes: `0` success; `1` verification or gate failure; `2` invalid arguments/knobs; `3` budget exceeded; `4` missing credentials or model unavailable. Every command prints a one-line summary and writes a JSON log to `data/logs/`.

**Makefile mapping:**
```
make setup                       # uv sync, check fonts/tesseract
make test | make lint
make demo                        # serve data/samples in replay mode + static web (no keys)
make verify SEED=7 N=500         # build to a temp dir, then verify (no keys)
make generate SEED=7 N=500       # build to data/builds/b0007-t1
make eval MODEL=<id>             # needs keys in env
make probe MODEL=<id>
make report                      # analyze + card
make audit                       # audit-sample then print instructions
make docker                      # docker build + smoke run
```

## 4. Python `Plugin` protocol (`core/plugin.py`)

```python
class Plugin(Protocol):
    family: str                                  # "evac" | "gauge"
    schema_version: str
    def knobs_model(self) -> type[BaseModel]: ...
    def sample_scene(self, base_seed: int, index: int, knobs: BaseModel) -> SceneSpecBase: ...
    def render(self, scene: SceneSpecBase, out_dir: Path) -> RenderResult: ...      # image path, render_meta
    def skills(self) -> list[Skill]: ...
    def edits(self) -> EditRegistry: ...                                             # flip/dist/abl edit menus
    def oracle1(self, scene, question) -> Gold: ...
    def oracle2_factory(self) -> Oracle2 | None: ...                                 # lives in verify/, may be None
    def conformance_fixtures(self) -> list[Path]: ...                                # golden scenes for tests/conformance
```

A new family is accepted when `tests/conformance/` passes: schema round-trip, determinism, oracle present, gates G01/G04/G05/G09/G12 run, and `build` produces a valid `items.jsonl`.

## 5. `ModelAdapter` protocol (`harness/adapters/base.py`)

```python
class ModelAdapter(Protocol):
    provider: str
    model_id: str
    async def answer(self, *, system: str, user_text: str, image_png: bytes,
                     max_tokens: int, temperature: float = 0.0,
                     json_schema: dict | None = None) -> AdapterResult: ...

class AdapterResult(BaseModel):
    raw_text: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    finish_reason: str | None
    error: str | None
```

Adapters: `anthropic.py`, `openai.py`, `google.py`, `openai_compat.py` (for OpenRouter, vLLM, Ollama or any OpenAI-compatible server). Adapters only translate; parsing, retries, caching, budget and scoring live in `runner.py`.

## 6. Assumptions

- The demo is single-user; concurrency is limited to a few simultaneous viewers.
- Live scene generation completes within ~3 s for `variants=["orig","flip","dist","abl","abl_ctrl"]` at 1280 px; otherwise the UI shows a spinner and falls back to a pre-built group from `data/samples/`.
