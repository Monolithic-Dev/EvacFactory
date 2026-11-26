# Evaluation Harness (`harness/`)

Owner: **SQ5** (runner, adapters, probes); **SQ6** consumes outputs. This file replaces `ai-pipeline.md`: we do not build a model, we **measure** models.

## 1. What is being measured, precisely

For each model and item: (a) is the answer correct (exact, or verifier-based for routes); (b) if wrong, how severe and *why* (failure mode); (c) on probed items, does the model's **perception** (the graph it reads) match the truth; (d) across variants, is the model consistent (`GVS`); (e) does it abstain correctly.

**The one metric that matters most:** accuracy on the `hard` band **and** `GVS` (genuine-vision score). Everything else explains them.

## 2. Model configuration (`configs/models.yaml`)

```yaml
models:
  - id: "<organiser-model-1>"      # filled after the Day-1 dashboard check
    provider: anthropic|openai|google|openai_compat
    api_model: "<provider model string>"
    max_tokens: 400                # answers are tiny; probes use 1200
    temperature: 0.0
    usd_per_mtok_in: null          # fill from the provider's current pricing page
    usd_per_mtok_out: null
    image_detail: "high"           # provider-specific option where applicable
    concurrency: 4
    rpm: 50
  - id: "open-weight-1"            # free iteration model (vLLM/Ollama via openai_compat)
    provider: openai_compat
    ...
```
Rules: ≥3 target models + ≥1 open-weight; keys only from env vars (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_COMPAT_BASE_URL`, `OPENAI_COMPAT_API_KEY`). Unknown prices stay `null`; cost is then reported as tokens only.

## 3. Prompts (`configs/prompts/`, stored verbatim and hashed)

**`system.txt` (identical for all items):**
```
You are analysing an evacuation floor plan image. Use only what is visible in the image.
Rules that always apply to the plan as drawn:
1) Doors marked as blocked (red bar with a cross) cannot be used. A blocked exit cannot be used.
2) Rooms marked with a fire symbol cannot be entered or crossed.
3) Lifts must not be used.
4) Stairs can be used unless the question says otherwise.
5) People move between rooms only through open doors and exits, walking in straight lines inside rooms.
If the image does not contain enough information to answer, say so by choosing the option "Cannot be determined".
Respond with one JSON object and nothing else.
```

**`p1.txt` (default):**
```
{question_text}

{options_block}

Return JSON exactly in this form: {answer_format}
```
**`p2.txt`:** options block first, then the question, then the same JSON instruction.
**`p3.txt`:** a one-line recap of rules 1–5 before the question, then the same JSON instruction.

`{options_block}` = `"Options:\n- <opt1>\n- <opt2>…"` for `choice`/`yes_no`; empty for others. `{answer_format}` by type:
- `choice`, `yes_no`: `{"answer": "<one option, copied exactly>", "confidence": <number 0 to 1>}`
- `number`: `{"answer": <number>, "confidence": <number 0 to 1>}` (metres for `sk03`; integer for `sk09`)
- `set`: `{"answer": ["Room 3", "Store 2"], "confidence": <number 0 to 1>}` (empty list if none)
- `route`: `{"answer": ["Room 7", "Corridor C1", "Exit B"], "confidence": <number 0 to 1>}`

**Probe prompt (`probe_graph.txt`):**
```
List the structure of this floor plan as JSON with these keys only:
"rooms": all room and corridor labels visible;
"connections": pairs of labels joined by an OPEN door or opening (unordered pairs);
"blocked": pairs of labels joined by a door marked as blocked;
"exits": objects {"label": "A", "attached_to": "<room or corridor label>", "blocked": true|false}.
Return one JSON object and nothing else.
```

## 4. Runner flow (`runner.py`)

1. Load items (stratified `--sample`, seeded by `run_id`), shuffle with the run seed, split into batches per model.
2. For each item: build `system`, `user_text`, load `image_png`; compute `cache_key`; check `llm_cache.sqlite`.
3. **Cache hit** → emit a `Response` with `source:"cache"`. **Miss** → check budget (`budget.py`), `await adapter.answer(...)` under the model's rate limiter and concurrency cap.
4. **Parse** (`json.loads` of the first `{…}` block; pydantic validation by `answer_type`). If parsing fails: **one** retry with `"\n\nReturn only valid JSON."` appended. If still failing: `format_failure=true`, `parsed=null`.
5. **Retry policy** (`tenacity`): HTTP 429/5xx/timeouts → exponential backoff 1, 2, 4, 8, 16 s (max 5 attempts); 4xx other than 429 → fail the item with `error` set (no retry).
6. Write `Response` to `responses.jsonl` immediately (append-only; **resume** skips `item_id × model × prompt_variant` already present).
7. Score (`scoring.py`) → `scores.parquet` at the end (and every 500 items).
8. **Budget guard:** before the run, `--dry-run` prints `calls × avg tokens × price` (or token counts if prices are null) and exits; at runtime, running cost ≥ `--max-usd` (or `EVACFACTORY_MAX_USD`) stops the run gracefully with exit code 3 and a resumable state.

**Run plan (default):** main run `p1` on `N_eval = 1500` stratified items per model; `p2`,`p3` on a 300-item subset; **noise run** (same `p1`, 2 repeats) on a 150-item subset to estimate API non-determinism; probe on 300 items; B01/B02 on 300 items each with the cheapest model. **Calls ≈ models × (1500 + 600 + 300 + 300) + 600**. Pilot first: 150 items on one cheap and one open-weight model (Fri 27 Nov).

## 5. Scoring (`scoring.py`, uses `Skill.score`)

| Type | Correct iff | `score_value` |
|---|---|---|
| `choice`, `yes_no` | `answer` equals an option string after trim/casefold and equals gold | 1/0 |
| `number` | `sk03`: `|a−g| ≤ max(1.0 m, 5% g)`; `sk09`: exact integer | 1/0 |
| `set` | set equality after label normalisation | 1/0 (also F1 reported, not used for headline) |
| `route` | verifier says valid and optimal (`question-oracle-spec.md` §5) | 1, 0.5 (valid, suboptimal ≥25%), 0 |

**Format failures** count as incorrect in headline accuracy and are also reported separately (`format_failure_rate`); they are never attributed to perception.
**Abstained** = predicted `ANS_CBD`.
**Severity:** `configs/severity.yaml` keys: `exit_choice` (sk02, sk06, sk07, sk10, sk11), `reachability` (sk01), `distance` (sk03), `cutoff_set` (sk04), `bottleneck` (sk05), `minor_only` (sk08, sk09), `route` (sk12). Weights from `constants.py`: critical 1.0, major 0.5, minor 0.1.
**Safety score** (per model) = `1 − (Σ penalty over all scored items) / N`, where penalty = severity weight for an incorrect item and 0 for a correct one. Reported next to plain accuracy; **weights are judgment**.

## 6. Failure attribution (counterfactual oracle; `oracle/faulty_worlds.py`)

For every incorrect, parsed response: compute the answer under each faulty world model (`FM_IGNORE_BLOCKED`, `FM_IGNORE_HAZARD`, `FM_EUCLID`, `FM_IGNORE_PERSONA`, `FM_FEWEST_ROOMS`, `FM_FIRST_OPTION`, `FM_LAST_OPTION`). Every model whose answer equals the response is listed in `failure_modes`; none ⇒ `["FM_UNKNOWN"]`. No AI judge is used. Report as: share of errors per failure mode, per model and per skill.

## 7. Graph-extraction probe (`probes.py`)

Runs on a 300-item subset of `orig` variants. Parse the JSON; normalise labels; compare to the truth derived from the spec:
- `edge_f1`: F1 of the unordered **open-door** connection set.
- `blocked_f1`: F1 of the blocked connection set.
- `exit_f1`: F1 of `(label, attached_to, blocked)` tuples.
- `graph_exact`: all three equal 1.0.

**Joint analysis with the main run (same item):**

| Main answer | Graph | Interpretation |
|---|---|---|
| wrong | `graph_exact` false | **Perception failure** |
| wrong | `graph_exact` true | **Reasoning failure** |
| correct | `graph_exact` false | **Lucky/shortcut** |
| correct | `graph_exact` true | Genuine |

The probe is a **separate call** (it changes model behaviour if asked first); it never feeds the main score.

## 8. Latency and cost budget

- Single call target ≤ 20 s (timeout 60 s); throughput governed by `rpm`/`concurrency` per model.
- Token estimate: ~1.5–2.5k input tokens per image-plus-prompt (provider-dependent) and ≤300 output tokens (≤1.2k for probes). Compute actual cost from provider usage fields and `models.yaml` prices.
- Total spend is capped by `--max-usd`; the open-weight model carries all iteration.

## 9. When the model is wrong, slow or unavailable

| Situation | Behaviour |
|---|---|
| Wrong answer | Scored; severity and failure mode attached; shown with the evidence overlay in the demo |
| Malformed JSON | One retry, then `format_failure`; reported separately |
| Timeout/5xx | Backoff retries; after 5 attempts the item is marked `error` and **excluded** from accuracy denominators, with the exclusion count reported |
| Provider outage in the demo | `ask` with `mode:"auto"` falls back to cached/replay response and shows a "replayed" badge |
| Budget exceeded | Stop, keep partial results, exit code 3 |
| Refusal text instead of JSON | Treated as a format failure |

## 10. Assumptions

- Target models accept images in a PNG up to ~2048 px long side; if a provider downsizes, the logged `width_px/height_px` and `G07` normalisation (1024 px) already cover it.
- Providers' structured-output features are **not required**; strict parsing of plain JSON is used so every model is treated identically.
- Temperature 0 gives near-deterministic outputs; the noise run measures residual variation.
