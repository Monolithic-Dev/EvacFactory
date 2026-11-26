# Edge Cases

Owner: **SQ10** (red team) with SQ3/SQ4. Each row: **what happens today** (if unhandled), **what should happen**, and the **concrete fix** with its location. IDs are referenced from `testing.md`. "Gate" names follow `validation-gates.md`.

## 1. Generation and geometry

| ID | Case | Today (unhandled) | Should happen | Fix |
|---|---|---|---|---|
| EC-01 | Guillotine fill cannot reach `n_rooms` | Infinite loop or wrong count | Resample ≤20 tries, then reject `GEN_FAIL` | `layout.py` retry loop with fixed random pool; funnel counts `GEN_FAIL` |
| EC-02 | Door lands on a corner or too close to wall end | Door overlaps another wall | Door always ≥1 cell from segment ends | Eligibility rule in `doors.py`; `G01` invariant 2 |
| EC-03 | Two doors on the same wall overlap | Visually merged gap; ambiguous | Doors on one wall keep ≥2 cells between them | Interval check in `doors.py` |
| EC-04 | Room with no adjacent corridor | Isolated room | Door to largest-boundary neighbour; else `GEN_FAIL` | `doors.py` fallback; `G01` invariant 6 |
| EC-05 | Start marker too near a wall/door | Marker overlaps door glyph | ≥2 cells from walls, ≥2 from door midpoints | `markers.py` rejection sampling |
| EC-06 | Exit perimeter segments all on one side | `sk08` impossible, weak decoys | Spread over ≥`min(n_exits,3)` sides when feasible | `doors.py` exit placement; `sk08` precondition |
| EC-07 | Stairs/lift rooms block all routes | Everything unreachable | Allowed (gives `ANS_NO_EXIT`) but capped by class-balance quotas | `sampler.py` quotas; G08 |
| EC-08 | Hazard room is a bottleneck that cuts the plan | Many "No exit" answers | Quota ≤10–15% of items per skill | `force_answer` + G08 |
| EC-09 | Extremely dense plan at low resolution | Strokes <2 px, labels unreadable | Raise resolution or reduce rooms; else reject | `RENDER_TOO_DENSE`; `G07` |

## 2. Rendering and legibility

| ID | Case | Today | Should happen | Fix |
|---|---|---|---|---|
| EC-10 | Label overlaps furniture or another label | OCR/vision failure unrelated to reasoning | Label relocated to largest free area; else reject | `labels.py` placement + `G04`, `G05` |
| EC-11 | Furniture glyph covers a door gap | Door looks closed | Glyphs excluded from door gaps and swing arcs | `clutter` rejection sampling; `G04` |
| EC-12 | Ablation patch covers more than the target | Patch hides other evidence or labels | Patch covers only the target element | ID-buffer coverage check in `G11` |
| EC-13 | Degradation destroys small text | `G05` fails post-degradation | Reduce level or reject | Degradation applied after clean gates; `G05` runs on final image |
| EC-14 | Legend lists a symbol not present (or misses one) | Misleading legend | Legend = exactly the present symbols | `legend_items` ↔ `render_meta` check in `G04` |
| EC-15 | Fonts missing in the Docker image | Boxes instead of text | Fail fast at startup | `make setup` checks fonts and `features.check("raqm")` (Tier 2) |
| EC-16 | Anti-aliasing blurs a 1-cell door at low res | Door gap vanishes | Min door gap 8 px at 1024 normalisation | `G07` |
| EC-17 | Pillow/Tesseract version change alters pixels | Hash drift | Pinned versions; `render_version` bump if intentional | `uv.lock`, Docker pin; `G12` |

## 3. Questions, answers and oracles

| ID | Case | Today | Should happen | Fix |
|---|---|---|---|---|
| EC-18 | Two exits tie or nearly tie | Two defensible answers | Reject unless margin ≥ max(2 m, 10%) | `G03` |
| EC-19 | Straight-line nearest exit equals walking nearest in all items | Heuristic solves the test | ≥50% decoy items in medium/hard | `sampler.py` quota; `B03` reported |
| EC-20 | Gold is `ANS_NO_EXIT` too often | Prior beats vision | Quota ≤10–15% | G08 |
| EC-21 | `sk04` set is large or empty | Hard to score/graph | Size-bucket quotas; empty list allowed | `sampler.py`; scoring accepts `[]` |
| EC-22 | Multiple correct routes for `sk12` | String match penalises valid routes | Verifier accepts any optimal route | `verifier.py` |
| EC-23 | Same room label twice | Ambiguous set/route answers | Unique labels | `G01` invariant 3 |
| EC-24 | Oracle 1 and Oracle 2 disagree | Silent wrong gold | Reject, log both answers, red-team review of patterns | `G06`; weekly `O2_DISAGREE` triage |
| EC-25 | Pixel quantisation shifts distances | False disagreement on numbers | Tolerance `max(0.5 m, 2%)` | `compare.py` |
| EC-26 | Hidden element is not decisive | "Cannot be determined" would be false | Item dropped; use `abl_ctrl` instead | possible-worlds check |
| EC-27 | Flip edit also changes something else | Not a minimal pair | Locality ≤3% of area, ≤2 elements | `G11` |
| EC-28 | Wording correlates with the answer class | Language shortcut | Template audit | `G10`, `B05` |

## 4. Harness, API and models

| ID | Case | Today | Should happen | Fix |
|---|---|---|---|---|
| EC-29 | Model returns prose around JSON | Parse failure | Extract first `{…}`; else one retry; else `format_failure` | `runner.py` |
| EC-30 | Model picks an option not in the list (typo, paraphrase) | Counted wrong silently | Casefold/trim; if still not an option → incorrect, tagged `off_option` | `scoring.py` |
| EC-31 | Provider rate limit or outage mid-run | Run dies | Backoff; resumable; partial results kept | `tenacity`, append-only `responses.jsonl` |
| EC-32 | Budget exceeded | Surprise spend | Graceful stop with exit code 3 | `budget.py`; `--dry-run` |
| EC-33 | Cache key collision across prompt edits | Stale answers reused | Key includes system/user prompt hashes | `cache.py` |
| EC-34 | Image downsampled by provider | Thin lines lost | Normalisation at 1024 px in `G07`; log sizes | `G07` |
| EC-35 | Two users hit `/ask` at once | Duplicate spend | Cache check inside a lock per `cache_key` | `runner.py` async lock |
| EC-36 | Path traversal in `/images/…` or IDs | File disclosure | ID regex + serve only from data dir | `deps.py` validators |
| EC-37 | Door flip on an `abl` or twin scene | Patch semantics break | Edits only on `orig` scenes; others return `mode_not_supported` | `edits.py` |
| EC-38 | Live generation exceeds 10 s | UI hangs | Timeout → sample group with banner | `ux-flows.md` §4 |

## 5. Data, statistics and process

| ID | Case | Today | Should happen | Fix |
|---|---|---|---|---|
| EC-39 | Learned shortcut detected (B05–B07 above chance) | Hidden leak | Resample/fix generator, rerun | `validation-gates.md` §3 rule |
| EC-40 | Generator changes after the audit | Audit no longer valid | Re-audit on a fresh sample | `audit-freeze` tag; CI fails if generator files changed since the tag when `audited` claim is on |
| EC-41 | Small cells (n<50) make noisy claims | Over-interpretation | Show wide CI; grey out; do not claim | `analysis-plan.md` §4 |
| EC-42 | Items filtered by one model's failures | Selection bias | Bands from knobs only; any model-filtered set is separate and labelled | `analysis-plan.md` §1 |
| EC-43 | Seed contamination | Models/teams memorise public items | Public seeds ≤9999; private seeds ≥10000 kept out of repo | `PUBLIC_SEED_MAX`; README policy |
| EC-44 | Hand-edited output slips in | Untraceable | Manifest hashes; `verify` fails on mismatch | `MANIFEST.json` |
| EC-45 | Tier-2 knobs leak into audited stats | Dilutes validity claims | `audited=false` and excluded from inference | `data-model.md` §6 rule 6 |
| EC-46 | Hindi/Tamil text wrong or mis-shaped | Embarrassing, invalid items | Native-speaker review; Tier 2 only; unaudited label | `generator-spec.md` §6 |
| EC-47 | Judge runs with different seeds or smaller machine | Crash or timeout | Fuzzed 10,000 seeds nightly; `N` small by default in `make verify` | `nightly.yml` |
| EC-48 | Venue Wi-Fi fails during the pitch | Demo dies | Replay mode, video, printed card | `distribution.md` §6 |

## 6. Scale limits (honest)

- **Breaks first:** plans with >40 rooms at ≤1024 px (strokes <2 px) and `clutter=3` with `label_density=2` (label collisions). Expect `RENDER_TOO_DENSE` and `OCR_FAIL` to rise; this is by design.
- **Build load:** 400 scenes with twins ≈ 5,000 images. A 10× build (4,000 scenes) needs sharded builds (`--seed` ranges) and ~8 GB disk; the code supports it, the demo does not need it.
- **Demo load:** designed for 1–3 simultaneous viewers; beyond that, serve the static replay bundle.
