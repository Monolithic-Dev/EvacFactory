# Phase 8: API & Demo App

## Header

- **Goal (done means):** `make demo` serves an **offline replay** demo (no keys, no network) at `http://localhost:8000`; the **live** mode generates a fresh group, asks a model, scores it, flips a door and switches persona; the proof panel, variants tab, results page and Validity Card page work; `evacfactory export-replay` produces a static bundle that runs with no backend.
- **Squad:** **SQ7** (lead, API + web), with **SQ5** (`ask_one`, `ReplayStore`), **SQ6** (results/summary data), **SQ8** (Make/Docker wiring), **SQ10** (UX/accessibility review).
- **Window:** Sat 28 Nov (API skeleton on sample JSON) → Mon 30 Nov (demo v0 on the Tier-0 build) → Tue 1 – Wed 2 Dec (variants, door flip, proof tab on the Tier-1 build) → Thu 3 Dec (final data + polish). **Share:** 10%.
- **Preconditions:** Phase 1 done. For data: `data/samples/` (Phase 6; Sat 28 Nov a hand-made 10-item sample `data/samples/` stub is enough to start), Phase 5 `ask_one`/`ReplayStore`/`score_response`, Phase 7 twins and `abl` for the Variants tab, Phase 9 `reports/analysis.duckdb` and `validity_card.json` for the Results and Card pages (until then use fixtures `tests/fixtures/results_sample.json`).
- **Specs implemented:** `api-spec.md` §1–§2 (style, auth, modes, errors, all endpoints), §3 (`serve`, `export-replay`), `ux-flows.md` (screens, flows F1–F6, states, accessibility), `architecture.md` §3 (API/Web components), §8 (security), `distribution.md` §3 (judge quickstart), §5 (monitoring), `testing.md` §2 T-API-01…04, §6 (manual QA), `edge-cases.md` EC-35…EC-38.

## Task breakdown

### A. API skeleton (Sat 28 Nov; SQ7)
1. **`api/errors.py`**: `class ApiError(Exception): code: str; status: int; message: str; details: dict`; subclasses/factories `invalid_id`(400), `invalid_knob`(422), `not_found`(404), `generation_failed`(500), `budget_exceeded`(402), `model_unavailable`(503), `rate_limited`(429), `mode_not_supported`(409); `install_handlers(app)` returns `{"error":{"code","message","details"}}` for `ApiError`, `RequestValidationError` (→ `invalid_knob` or `invalid_id` where applicable) and unexpected exceptions (→ 500 `generation_failed`, message generic; stack trace only in logs).
2. **`api/models.py`**: pydantic models `PublicItem` (Item without `answer`, `answer_aux`, `oracle`, `evidence.elements`, `shortcut`, `twins` values), `CreateSceneRequest` (`seed`, `skill_id`, `persona`, `band`, `style`, `knobs`, `variants`), `CreateSceneResponse`, `AskRequest` (`model_id`, `prompt_variant`, `mode`), `AskResult` (exact fields in `api-spec.md` §2), `ScoreRequest`, `EditRequest` (`scene_id`, `skill_id`, `persona`, `edit`), `EditResponse`, `ProofResponse`, `HealthResponse`, `ModelInfo`, `ResultsSummary`.
3. **`api/deps.py`**: `ID_RE = re.compile(ID_REGEX)`; `validate_id(value, field) -> str` (raises `invalid_id`); `class BuildStore(build_dir)` loading `items.index.json` and `scenes.jsonl` lazily, with `get_item(item_id)`, `get_scene(scene_id)`, `get_render_meta(scene_id, variant)`, `image_path(sha)`, **all paths resolved and checked to lie under `EVACFACTORY_DATA_DIR`** (`Path.resolve().is_relative_to`; EC-36); `get_settings()` reads `EVACFACTORY_MODE`, `EVACFACTORY_DATA_DIR`, `EVACFACTORY_MAX_USD`, optional `DEMO_TOKEN`; dependency `require_token` (only if `DEMO_TOKEN` set).
4. **`api/main.py`**: `create_app(build_dir: Path, mode: Literal["live","replay"]) -> FastAPI` registering routers under `/api/v1`, CORS limited to `http://localhost:5173` and the served origin, `install_handlers`, static mount for `web/dist` at `/`, and middleware that logs one JSON line per request (`id`, route, status, latency) to `data/logs/api.jsonl`.
5. **Routes (`api/routes/`)**, each function named and typed as below:
   - **`scenes.py`:** `POST /scenes` `create_scene(req)` (live only; replay → `mode_not_supported` unless a sample group matching the request exists); calls `families.evac.scene.sample_scene` + `Sampler.build_group` + `build_twins` + renders into a **temp session build dir** under `data/demo_sessions/<uuid>/` (cleaned at startup) with a **3 s soft timeout**, then falls back to a random matching sample group (`reason="timeout"`); `GET /scenes/{scene_id}` `get_scene`; `GET /scenes/{scene_id}/render-meta` `get_render_meta(variant)`; `GET /images/{image_sha256}.png` `get_image` (content-type `image/png`, `Cache-Control: public, max-age=31536000, immutable`).
   - **`items.py`:** `GET /items/{item_id}` `get_item(reveal: bool=False)` (public view unless `reveal=true`); `GET /items/{item_id}/overlay` `get_overlay`; `GET /items/{item_id}/proof` `get_proof` (gates, oracle block, shortcut fields, `baselines` for the skill from `baselines/*.json`, `audit.in_sample` from `audit/summary.json`); `POST /items/{item_id}/ask` `ask(req)`: validates ids, rate limit **10 live asks/min/client** (in-memory token bucket keyed by client IP), calls `harness.runner.ask_one(item, model_id, prompt_variant, mode)`, scores with `score_response`, returns `AskResult` including `gold` (revealed after asking); `POST /items/{item_id}/score` `score_manual(req)`.
   - **`edits.py`:** `POST /edits` `apply_edit_endpoint(req)`: only for `variant=="orig"` scenes (else `mode_not_supported`; EC-37); builds the edited scene via `edits.apply_edit`, re-asks Oracle 1 and Oracle 2 (`oracle_agree`), renders, returns `{"scene_id": "<id>-ed01", "items":[PublicItem], "gold_changed": bool, "oracle_agree": bool}`; in replay mode serves precomputed flips from the `flip` twin when `target_id` matches the flip edit, else `mode_not_supported`.
   - **`models.py`:** `GET /models` lists `configs/models.yaml` ids with `live` = key present, `replay_items` = count from `ReplayStore`.
   - **`results.py`:** `GET /results/summary?run_id=` reading `reports/summary_<run_id>.json` produced by Phase 9 (`analysis`), with `by_skill_band` (n, acc, ci), `gvs`, `safety`.
   - **`card.py`:** `GET /validity-card` returns `validity_card.json` (404 → `not_found` until Phase 9).
   - **`GET /health`** in `main.py`: `{"status","mode","version","commit"}`.
6. **Seed the API with `data/samples/`:** `tests/e2e/test_api_samples.py` loads `data/samples` as a `BuildStore`.

### B. Web app (SQ7; Vite + React + TypeScript + Tailwind + Recharts)
7. **Scaffold (`web/`):** `npm create vite@latest web -- --template react-ts`; add `tailwindcss`, `recharts`, `openapi-typescript`, `@playwright/test`; `web/vite.config.ts` with proxy `/api` → `http://localhost:8000`; `package.json` scripts `dev`, `build`, `build:static` (`vite build --mode static`), `types` (`openapi-typescript http://localhost:8000/openapi.json -o src/types/api.d.ts`), `test:e2e`.
8. **`src/api/client.ts`**: typed functions `createScene, getItem, getProof, ask, applyEdit, getModels, getResults, getCard` using `fetch`; error type `ApiErrorPayload`; `src/api/static.ts` implementing the same interface from `/replay/index.json` etc. for `VITE_MODE=static`; `src/api/index.ts` exports whichever is active.
9. **Pages (`src/pages/`):** `ExamHall.tsx` (layout of `ux-flows.md` §2), `Results.tsx` (heatmap + panels F1–F8 subset), `Card.tsx` (renders `validity_card.json`), `About.tsx` (pipeline diagram image + limitations text).
10. **Components (`src/components/`):** `Controls.tsx` (seed, skill, persona, band, style, Generate), `PlanViewer.tsx` (image + overlay toggle + door hit-boxes from `render_meta.elements` with `tabIndex=0`, Enter/click flips), `QuestionPanel.tsx`, `ModelSelect.tsx`, `ResultCard.tsx` (✓/✗ with icon and text, severity chip, failure-mode chips, source badge, latency), `ProofTabs.tsx` (gate badges G01–G12, "Oracle 1 = Oracle 2 ✓", baselines mini-bars), `VariantsTab.tsx` (five thumbnails + GVS chip), `Heatmap.tsx` (CSS grid; cell = acc with CI on hover/focus), `ModeBadge.tsx` (`LIVE`/`REPLAY`), `Toasts.tsx`.
11. **State handling (ux-flows §4):** loading skeleton and 10 s timeout → "Using a pre-built example"; ask spinner with elapsed seconds and Cancel (AbortController); `format_failure` → grey card with expandable raw text; `model_unavailable` → auto-switch to `replay` with a "Replayed" badge; empty results message.
12. **Accessibility (ux-flows §5):** icon + text for every status; focus ring; keyboard door flip; `alt` text from question and a hidden plan description (`"Evacuation plan with N rooms, M exits…"`); WCAG AA contrast; `prefers-reduced-motion`.

### C. Replay and static build (Thu 3 Dec for final; stub Mon)
13. **`evacfactory export-replay --build <dir> --runs <r001,…> --out demo/replay/`** (`cli.py` + `pipeline.export_replay`): writes `index.json` (items subset ≤400: stratified, includes all twins for ≥30 groups), `items/<id>.json` (public + revealed after-ask data), `images/…`, `overlays/…`, `responses/<model>.json`, `results.json`, `validity_card.json`, `models.json`; total size ≤150 MB; **precomputed door-flips**: for 30 groups include the `flip` twin so the "Flip door (precomputed)" button works offline.
14. **`make demo`** target: `uv run evacfactory serve --build data/samples --mode replay --port 8000` after `cd web && npm ci && npm run build` (or uses a prebuilt `web/dist` committed in the Docker image); **`make web`** builds the app; **Docker** `Dockerfile` second stage `node:20-slim` builds `web/dist` and copies it into the Python image.
15. **`scripts/predemo.sh`** (SQ8 with SQ7): health check → create scene (live or sample) → ask cached model → score → door flip → proof → card; prints the failing step; exit non-zero on failure.

### D. Tests (named)
- API: `tests/e2e/test_api.py::test_health`, `::test_models_list`, `::test_get_item_hides_gold_unless_reveal`, `::test_ask_replay_returns_scored_result`, `::test_ask_rate_limited_after_10`, `::test_create_scene_live_returns_group` (marked `slow`), `::test_create_scene_timeout_falls_back_to_sample`, `::test_edit_toggle_blocked_changes_gold` (T-API-04), `::test_edit_on_twin_scene_rejected` (EC-37), `::test_openapi_matches_spec` (T-API-01: every path/method in `api-spec.md` §2 exists; schemathesis-style checks on the OpenAPI document).
- Security: `tests/e2e/test_api_security.py::test_invalid_id_chars_rejected`, `::test_path_traversal_blocked` (T-API-02), `::test_image_route_only_serves_data_dir`.
- Replay: `tests/e2e/test_replay_bundle.py::test_export_replay_complete`, `::test_static_mode_loads_without_backend`.
- UI (Playwright, `web/tests/e2e/`): `demo.spec.ts::first_paint_under_3s`, `::ask_shows_result_card`, `::door_flip_updates_gold_banner`, `::persona_toggle_updates_rules_banner`, `::proof_tab_shows_gates`, `::variants_tab_shows_five_images`, `::offline_replay_works` (browser context offline; T-API-03), `::keyboard_flip_door`, `::axe_no_critical_violations` (`@axe-core/playwright`).

## Real-world engineering concerns

- **Concurrency/shared state:** generation is stateless per request (session directories are unique UUIDs); cache lookups use the Phase 5 per-key lock so two viewers asking the same thing cause one call (EC-35).
- **Rate limiting and cost:** `ask` limited per client; global `EVACFACTORY_MAX_USD` guard; live asks always go through `BudgetGuard`; failures degrade to replay.
- **Timeouts and graceful degradation:** every live path has a time limit and a replay fallback (EC-38); the UI never shows a blank state.
- **Security:** ID regex; path resolution under the data dir; fixed content types; CORS limited; no model text rendered as HTML (React escapes; `dangerouslySetInnerHTML` forbidden by an ESLint rule); `DEMO_TOKEN` optional bearer auth for exposed deployments.
- **Observability:** JSON request logs; `GET /health` shows mode/commit; the pre-demo script exercises the whole path.
- **Idempotency:** `POST /scenes` with the same `seed` and parameters returns the same `scene_id` and images (deterministic generation), so repeated clicks do not diverge.

## Definition of done

- [ ] `docker run --rm -p 8000:8000 evac-factory:1.0.0 make demo` shows the Exam Hall with the `REPLAY` badge; first plan visible in **<3 s** on a laptop; works with Wi-Fi off.
- [ ] In replay: Ask a cached model → ✓/✗ result card with severity, failure-mode chips and source badge `replay`; "Flip door (precomputed)" updates the gold banner; persona toggle changes the question and gold; Proof tab lists G01–G12 badges and "Oracle 1 = Oracle 2 ✓"; Variants tab shows five images and a GVS chip.
- [ ] In live mode (keys set): `POST /scenes` returns in ≤3 s p95 (or falls back with a banner); door flip returns `gold_changed` and `oracle_agree`; ask works for ≥1 real model; rate limit returns `rate_limited` on the 11th call in a minute.
- [ ] `GET /openapi.json` contains every endpoint of `api-spec.md` §2; all tests in section D pass; Playwright axe check has zero critical violations.
- [ ] Results page renders the heatmap from `reports/summary_<run_id>.json` and the Card page renders `validity_card.json` (using final data after Phase 9; fixtures before).
- [ ] `evacfactory export-replay` output opens via `npm run preview -- --mode static` with the network disabled and all flows above work (except live-only controls, which are replaced by precomputed ones).
- [ ] `scripts/predemo.sh` exits 0; CI green; tag `phase-8-done` (Thu 3 Dec).

## Risks and blockers

| Risk | Mitigation |
|---|---|
| Live generation too slow | 3 s soft timeout → sample fallback with a banner; pre-render a pool of 20 groups at startup in live mode |
| Hit-testing doors misaligned (px vs DPR) | Use `render_meta` px in the image's natural size and scale by `img.clientWidth/naturalWidth`; Playwright test clicks a known door |
| Bundle too large for submission | Cap replay items at 400; JPEG overlays in replay (PNG remains in the dataset); document size |
| UI polish eats time | Strict scope: Exam Hall first; Results/Card pages use simple tables if charts slip; no extra pages |
| Real model unavailable in the live demo | Auto-fallback to replay with a visible badge; practice the failure on purpose |

## Time budget

10% of build effort, spread over Sat–Thu. **Cut first:** `About.tsx`, heatmap hover details, axe test, `DEMO_TOKEN`. **Cut next:** live scene generation (replay-only demo remains acceptable), Variants tab thumbnails (list view). **Never cut:** Exam Hall flow with ✓/✗ and true-route overlay, Proof tab, replay mode, `predemo.sh`.

## Handoff

Phase 9 can supply `reports/summary_<run_id>.json`, `validity_card.json`; Phase 11 can package the Docker image and the replay bundle and record the video using the demo script in `roadmap.md` §6. **Tag:** `phase-8-done` (Thu 3 Dec); interim tags `demo-v0` (Mon 30 Nov) and `demo-v1` (Wed 2 Dec).

## Assumptions

- Node 20 is available in the Docker build stage; the Python image serves the prebuilt `web/dist`.
- `data/demo_sessions/` is ephemeral and git-ignored; the API deletes sessions older than 6 hours at startup.
- The summary JSON shape is defined by `api/models.py::ResultsSummary`; Phase 9's `analysis` writes it.
