# Phase 5: Evaluation Harness & Pilot

## Header

- **Goal (done means):** `evacfactory eval` runs ≥3 target models plus one open-weight model over a build with strict JSON parsing, SQLite cache, resume, budget guard and scoring; `evacfactory probe` runs the graph-extraction probe; the **pilot (150 items, Sun 29 Nov morning)** is run and a decision is recorded in `reports/pilot.md`.
- **Squads:** **SQ5** (lead), **SQ6** (pilot report and `analysis/stats.py` extensions). **Window:** Thu 26 – Sun 29 Nov (adapters Thu–Fri; runner Fri–Sat; probes and pilot Sat–Sun). **Share:** 8%.
- **Preconditions:** Phase 1 done (`harness/adapters/base.py`, prompts in `configs/prompts/`, `configs/models.yaml` template, `docs/rules.md` with model/credit facts). For real runs: API keys in the environment, models named in `configs/models.yaml`. Pilot additionally needs `data/builds/pilot` from Phase 3 (`scripts/pilot_build.py`).
- **Specs implemented:** `evaluation-harness.md` §2–§10; `api-spec.md` §3 (`eval`, `probe`) and §5 (`ModelAdapter`); `data-model.md` §4 (`Response`, `Score`, `ProbeResult`); `question-oracle-spec.md` §8–§9 (scoring severity, faulty worlds hook); `analysis-plan.md` §2 (metrics definitions used by the pilot); `testing.md` §2 T-HAR-01…05; `edge-cases.md` EC-29…EC-35.

## Task breakdown

### A. Adapters (`harness/adapters/`)
1. **`mock.py`**: `class MockAdapter(ModelAdapter)` with profiles `perfect`, `euclid`, `first_option`, `random`, `abstainer`; constructor takes an `item_lookup: dict[str, Item]` and a seeded RNG; `answer()` inspects a hidden `item_id` hint passed in `user_text` footer `[[item:<id>]]` (test-only; stripped by the runner for real adapters) and returns a JSON string in the prompt's format. Used for all tests without keys.
2. **`anthropic.py`, `openai.py`, `google.py`, `openai_compat.py`**: each `class XAdapter(ModelAdapter)` with `async answer(*, system, user_text, image_png, max_tokens, temperature=0.0, json_schema=None) -> AdapterResult`. Rules common to all: image sent as base64 PNG; timeout 60 s via `httpx.AsyncClient(timeout=60)`; map provider errors to `AdapterError(kind, status, retriable)`; read token usage from the provider's usage fields; **never log request headers or keys**; `json_schema` ignored unless the provider flag in `models.yaml` enables structured output (default off so all models are treated alike); `openai_compat` reads `OPENAI_COMPAT_BASE_URL`/`OPENAI_COMPAT_API_KEY` (vLLM/Ollama/OpenRouter).
3. **`registry.py`**: `build_adapter(model_cfg: ModelCfg) -> ModelAdapter` selecting by `provider`; raises `MissingCredentials(provider, env_var)` (exit code 4) when the key env var is empty.
4. **Adapter tests without network:** `tests/unit/test_adapters.py::test_anthropic_request_shape`, `::test_openai_request_shape`, `::test_google_request_shape`, `::test_error_mapping_429_retriable`, `::test_no_keys_in_logs` using `httpx.MockTransport` and recorded fixtures in `tests/fixtures/adapters/*.json`.

### B. Prompts, parsing, cache, budget
5. **`prompts.py`**: `load_prompts(dir) -> Prompts`; `build_prompt(item: Item, variant: Literal["p1","p2","p3"]) -> BuiltPrompt(system, user_text, system_sha, user_sha)` (templates and `{answer_format}` per answer type exactly as in `evaluation-harness.md` §3); `options_block(options) -> str`; **prompt hashes** stored in `run_config.json`.
6. **`parse.py`**: `parse_answer(raw: str, answer_type: AnswerType, options: list[str] | None) -> ParseResult(parsed: dict | None, ok: bool, reason: str | None)`: extract the first balanced `{…}` block (own scanner, not regex-only), `json.loads`, validate `{"answer":…, "confidence":0..1}` by type (choice/yes_no: string; number: finite float; set/route: list of strings; confidence optional → `None`); never `eval`; refusal prose → `ok=False, reason="no_json"` (EC-29).
7. **`cache.py`**: `class LLMCache(path)` backed by SQLite (WAL, table `responses(cache_key TEXT PRIMARY KEY, raw_text TEXT, input_tokens INT, output_tokens INT, latency_ms INT, finish_reason TEXT, created_at TEXT)`); `cache_key(model_id, prompt_variant, system_sha, user_sha, image_sha256, params) -> str`; `get`, `put`; an `asyncio.Lock` per key to avoid duplicate in-flight calls (EC-33, EC-35).
8. **`budget.py`**: `class BudgetGuard(max_usd: float | None)`; `estimate(items, model_cfg, avg_in_tokens=2200, avg_out_tokens=250) -> Estimate(calls, usd | None, tokens)` (usd `None` when prices are null); `record(usage, model_cfg)`; `exceeded() -> bool`; raises `BudgetExceeded` caught by the runner (exit code 3).

### C. Runner, scoring, resume
9. **`runner.py`**
   - `async def run_eval(build_dir: Path, model_ids: list[str], *, sample: int, prompt: str = "p1", run_id: str, max_usd: float | None, resume: bool = True, dry_run: bool = False, seed: int | None = None, baseline: Literal["blind","swap"] | None = None, cache_ns: str = "", repeat: int = 1) -> RunSummary`. `baseline="blind"` sends the question with no image (prompt states no image is available; still JSON); `baseline="swap"` pairs each question with a different scene's image chosen by the run seed (these implement `B01_blind` and `B02_image_swap`); `cache_ns` is prefixed to every cache key so a repeat run (noise run) makes fresh calls; `repeat=N` runs each item N times with namespaces `ns#1…#N`.
   - Steps (spec `evaluation-harness.md` §4): load `items.jsonl`; stratified sample over `skill × band` using `numpy.random.default_rng(seed or hash(run_id))`; for each model create `asyncio.Semaphore(concurrency)` and `AsyncLimiter(rpm, 60)`; for each item build prompt, load PNG, compute `cache_key`, return cached or call `adapter.answer`; parse; on parse failure one retry with `"\n\nReturn only valid JSON."` appended; then `format_failure=True`; retry policy with `tenacity` (429/5xx/timeouts: waits 1, 2, 4, 8, 16 s, max 5; other 4xx: fail the item with `error`); append a `Response` JSON line **immediately** to `data/runs/<run_id>/responses.jsonl` (fsync every 50 lines); `resume=True` skips `(item_id, model_id, prompt_variant)` already present; `dry_run=True` prints the estimate and exits 0 without calls.
   - `async def ask_one(item, model_id, prompt_variant, *, mode: Literal["auto","live","replay"]) -> Response` (used by the API in Phase 8): `replay` reads from `ReplayStore`, `live` calls the adapter (budget + rate limit), `auto` tries cache/replay then live.
   - Writes `run_config.json` (`models`, `prompts` hashes, `sample`, `seed`, `commit`, `build_id`, `max_usd`) and `summary.json`.
10. **`scoring.py`**: `score_response(item: Item, scene: SceneSpec, response: Response) -> Score` calling the skill's `Skill.score`; sets `abstained = (parsed.answer == ANS_CBD)`; `failure_modes` from `oracle/faulty_worlds.attribute(item, scene, pred)` — **if that module is not yet merged (Phase 7), return `["FM_UNKNOWN"]`** and log a warning; `write_scores(scores, path)` (Parquet, sorted by `(skill_id, band, item_id)`).
11. **CLI wiring (`cli.py`)**: `eval` → `run_eval` (+ prints estimate first; honours `--dry-run`, `--resume`, `--max-usd`, `--models`, `--sample`, `--prompt`, `--run-id`); exit codes 3 (budget) and 4 (credentials). `probe` → `harness/probes.py::run_probe(...)`.
12. **`replay.py`**: `class ReplayStore(runs_dir)` loading `responses.jsonl` into a dict keyed `(item_id, model_id, prompt_variant)`; `get(...) -> Response | None`.

### D. Graph-extraction probe
13. **`probes.py`**: `truth_graph(scene) -> ProbeTruth(open_edges: set[frozenset[str]], blocked_edges, exits: set[tuple[str,str,bool]])` from the spec (open doors between **labels**, exits as `(label, attached_label, blocked)`); `parse_probe(raw) -> ProbePred`; `score_probe(truth, pred) -> ProbeResult` (`edge_f1`, `blocked_f1`, `exit_f1`, `graph_exact`); `async run_probe(build_dir, model_ids, sample=300, run_id)` using the probe prompt from `configs/prompts/probe_graph.txt`, `max_tokens` from `models.yaml` probe value (1200), writing `runs/<run_id>/probe.jsonl`.

### E. Pilot (Sun 29 Nov, morning)
14. **`scripts/pilot_report.py`** (SQ6): `python scripts/pilot_report.py --run data/runs/pilot-r001,data/runs/pilot-r002 --out reports/pilot.md` produces: accuracy by band and skill with Wilson CIs (`analysis/stats.py::wilson_ci`), format-failure rate, cost/tokens, B03 accuracy on the same items, hard-band accuracy of the best model, and a **decision block**:
    - If best-model accuracy on the `hard` band ≥ 90% at max knobs: **escalate** (raise `n_rooms`, `loop_density`, `clutter`, `label_density`; enable degradation 1–2 in Phase 7) and re-pilot on Mon 30 Nov; if still ≥90% after escalation, **pivot the family** (gauge → promote to flagship or start P&ID/pill-organiser using the shared core) and log it.
    - If accuracy on `easy` < 60%: suspect rendering or prompt problems; inspect 20 errors by hand before touching difficulty.
    - If format failures > 5%: fix prompts/parser before anything else.
15. **Run the pilot:** `uv run evacfactory eval --build data/builds/pilot --models <cheap-model>,<open-weight-model> --sample 150 --prompt p1 --run-id pilot-r001 --max-usd <cap> --dry-run` then the same without `--dry-run`. Commit `reports/pilot.md` and the decision.

### F. Tests (named)
- `tests/unit/test_parse.py::test_valid_json`, `::test_json_with_prose`, `::test_trailing_comma_fails`, `::test_wrong_types`, `::test_empty_output`, `::test_refusal_text` (T-HAR-01).
- `tests/unit/test_cache.py::test_second_run_zero_calls`, `::test_prompt_byte_change_misses` (T-HAR-02), `::test_concurrent_same_key_single_call` (EC-35).
- `tests/unit/test_runner_flags.py::test_blind_baseline_sends_no_image`, `::test_swap_baseline_uses_other_scene`, `::test_cache_ns_forces_fresh_calls`, `::test_repeat_runs_n_times`.
- `tests/unit/test_budget.py::test_estimate_without_prices`, `::test_budget_exceeded_stops_and_resumes` (T-HAR-03).
- `tests/unit/test_scoring.py::test_choice_option_normalisation`, `::test_number_tolerance`, `::test_set_equality`, `::test_off_option_incorrect`, `::test_abstained_flag` (T-HAR-04).
- `tests/unit/test_prompts.py::test_variants_differ_but_same_semantics`, `::test_answer_format_per_type`.
- `tests/unit/test_probes.py::test_truth_graph_from_golden`, `::test_probe_f1_known_values`.
- `tests/e2e/test_eval_mock.py::test_eval_with_mock_200_items` (writes responses, scores; accuracy matches profile within sampling error), `::test_resume_after_kill` (kill the run after 50 items; resume completes without duplicates).

## Real-world engineering concerns

- **Rate limits and timeouts:** per-model `rpm` and `concurrency`; exponential backoff; `Retry-After` honoured when present; timeouts produce an `error` line, not a crash.
- **Idempotency:** `responses.jsonl` is append-only; resume keys on `(item_id, model_id, prompt_variant)`; cache keys include prompt hashes, so editing a prompt invalidates correctly.
- **Cost safety:** `--dry-run` first, `--max-usd` always set for real runs; the runner stops *before* starting a call that would exceed the cap.
- **Secrets:** keys only from env; redact `Authorization`/`x-api-key` in logs; no request bodies logged at INFO.
- **Treat model output as untrusted:** parse with `json.loads` only; cap `raw_text` stored length at 20 kB.
- **Fairness:** identical prompts and parameters for every model; provider-specific structured-output features off by default.
- **Observability:** run summary prints calls, cache hits, format failures, errors, tokens, cost; `data/logs/eval-<run_id>.jsonl` for per-call timing.

## Definition of done

- [ ] `evacfactory eval --dry-run` prints calls and cost (or tokens when prices are `null`) and exits 0 with **zero** network calls (verified by running with network disabled).
- [ ] Mock run on 200 items completes; accuracy of each mock profile is within ±5 points of its expected value; re-running the same command makes 0 adapter calls (cache) and 0 duplicate lines (resume).
- [ ] Each configured real adapter answers **one** test item successfully; evidence in `reports/adapter_smoke.md` (model id, latency, parsed answer, tokens).
- [ ] Kill-and-resume test passes; budget stop returns exit code 3 and resumes.
- [ ] Probe on 20 items produces `ProbeResult`s with `edge_f1` in [0,1].
- [ ] `reports/pilot.md` committed by **Sun 29 Nov 14:00** with the decision block filled; the decision is announced in the channel.
- [ ] CI green; tag `phase-5-done`.

## Risks and blockers

| Risk | Mitigation |
|---|---|
| Target models/keys unknown until the dashboard | Build and test with the mock and `openai_compat` (local open-weight); real adapters are thin and tested with recorded fixtures |
| Provider returns images >limit or downsizes | Log `width_px/height_px`; G07 normalises at 1024; if rejected, set `DEFAULT_RES=1024` in `configs/knobs.default.yaml` |
| Format failures high for one model | Inspect raw outputs; adjust the shared prompt wording (applies to all models; re-hash); never special-case a model |
| Pilot shows saturation or broken easy items | Follow the decision block; escalate or pivot; do not tune prompts to inflate scores |
| Credits too small for 1,500 items × models | Reduce `N_eval` (stratified 1,000), drop `p2/p3` subset to 150, rely on open-weight for iteration; state the change in `ANALYSIS_PLAN.md` before the final run |

## Time budget

8% of build effort. **Cut first:** `google.py` (if no Google model among targets), probe polish, `ReplayStore` extras. **Cut next:** the noise run and `p2/p3` subsets (Phase 9). **Never cut:** parsing, cache, resume, budget guard, pilot.

## Handoff

Phase 6 can assume `run_eval`, `score_response`, `ReplayStore` and the `eval/probe` CLI exist. Phase 8 can assume `ask_one`. Phase 9 can assume probe scoring and run outputs conform to `data-model.md` §4. **Tag:** `phase-5-done` (Sun 29 Nov, after the pilot decision).

## Assumptions

- Provider SDKs are not required for requests (plain `httpx`), but the packages are listed in `pyproject.toml` for typing and fallback; the adapter code uses whichever is already stable in the environment.
- Average token estimates (2.2k in / 250 out) are placeholders for `--dry-run`; real usage replaces them from the first run.
- The `[[item:<id>]]` hint for the mock adapter is test-only and stripped before any real call.
