# Testing

Owners: **SQ4** (verification tests), **SQ8** (CI), **SQ10** (fuzz, red team); every squad owns unit tests for its own folder. Calibrated to a 12-day build: heavy where wrong answers destroy validity (oracles, gates, determinism), light on UI polish.

## 1. Strategy by layer

| Layer | Tooling | What it covers | When it runs |
|---|---|---|---|
| **Unit** (`tests/unit/`) | `pytest`, `pytest-xdist` | Schemas, geometry helpers, door placement, symbol drawing, severity rules, scoring, parsers | every push |
| **Property-based** (`tests/property/`) | `hypothesis` | Oracle invariants, serialisation round-trips, geometry invariants (§3) | every push (fast profile); nightly (extended profile) |
| **Metamorphic** (`tests/property/`) | `hypothesis` | Transformations that must (or must not) change gold (§4) | every push / nightly |
| **Golden** (`tests/golden/`) | `pytest` | 20 hand-built scenes with known answers (checked by two people) | every push |
| **Conformance** (`tests/conformance/`) | `pytest` | Any `Plugin` (evac, gauge) satisfies the contract | every push |
| **Fuzz** (`tests/fuzz/`) | custom runner | 10,000 random seeds through generation (+ 1,000 through render + Oracle 2); crash and yield stats | nightly |
| **Integration / e2e** (`tests/e2e/`) | `pytest`, `httpx`, Playwright (demo smoke) | `build → verify → eval (mock adapter) → analyze → card`; API happy paths; replay demo loads | every push (small), nightly (larger) |
| **Static checks** | `ruff`, `mypy` (core), `import-linter`, `gitleaks` | Style, types, **Oracle 2 independence**, secrets | every push |

**Mock adapter** (`harness/adapters/mock.py`): deterministic fake model (e.g. returns gold with probability *p*, or always the Euclid-nearest exit) so analysis and API tests need no keys.

## 2. Critical test cases per feature

**Generator (`SQ1`)**
- T-GEN-01 Same `(base_seed, index, knobs)` ⇒ identical `SceneSpec` JSON bytes across two runs and two machines (CI matrix).
- T-GEN-02 For 10,000 seeds: all accepted scenes satisfy `G01` invariants; `GEN_FAIL` rate reported (< 5% target).
- T-GEN-03 Knob bounds: each out-of-range knob raises `invalid_knob`.
- T-GEN-04 Sub-streams are independent: changing `clutter` does not change the layout or door set.

**Renderer (`SQ2`)**
- T-RND-01 Rendered image hash is stable; `render_meta` bounding boxes lie inside the canvas.
- T-RND-02 Min stroke/gap/label size at 1024 normalisation (G07) for 200 random scenes.
- T-RND-03 Every legend item present in the image appears in `legend_items`, and vice versa.
- T-RND-04 Ablation patch covers only the target element (ID-buffer check).

**Oracle 1 and skills (`SQ3`)**
- T-O1-01 All 20 golden scenes: gold equals the hand-computed answer for every skill supported.
- T-O1-02 Persona filter: wheelchair graph never contains stair rooms or step exits.
- T-O1-03 Margin rule: for items passing G03, the runner-up is ≥ threshold farther.
- T-O1-04 Route verifier accepts all optimal routes and rejects: a wall-crossing hop, a blocked door, a fire room, a missing start, a wrong exit.
- T-O1-05 Possible-worlds: for a hidden decisive door, answers differ across states; for an irrelevant one, they match.

**Oracle 2 (`SQ4`)**
- T-O2-01 On golden scenes, Oracle 2 equals Oracle 1 for all supported skills (100%).
- T-O2-02 Nightly: ≥ the agreement target on 1,000 random seeds (target 99%; the Day-6 kill criterion is 95%).
- T-O2-03 **Independence:** import-linter contract fails the build if `verify/oracle2` imports `families/evac/oracle`, `families/evac/render`, or `networkx`.
- T-O2-04 Deliberate **mutation test of the oracles**: inject a bug into Oracle 1 (e.g. ignore `blocked`) and into the renderer (e.g. shift one door by one cell); assert that `G06` catches each at ≥95% of affected items.

**Gates and baselines (`SQ4`, `SQ6`)**
- T-GATE-01 Each gate has a "known-bad" fixture that it must reject with the right reason code, and a "known-good" fixture that it must accept.
- T-BASE-01 `B03_euclid_nearest` equals the hand-computed straight-line answer on golden scenes.
- T-BASE-02 Learned baselines train on the training build (base seed 5001) and test on the final build (base seed 7); assert no `scene_id` overlap.

**Harness (`SQ5`)**
- T-HAR-01 Parser: valid JSON, JSON with prose, trailing commas, wrong types, empty output → expected `parsed`/`format_failure`.
- T-HAR-02 Cache: second run of identical request makes zero adapter calls; changing any prompt byte misses the cache.
- T-HAR-03 Budget: with a tiny `--max-usd`, the run stops with exit code 3 and resumes correctly.
- T-HAR-04 Scoring for each answer type including tolerances and `ANS_CBD`.
- T-HAR-05 Attribution: for crafted wrong answers, `failure_modes` contains the expected faulty-world labels.

**Analysis (`SQ6`)**
- T-ANA-01 Wilson/Clopper–Pearson against known values (e.g. 0/120 ⇒ upper bound ≈0.0247).
- T-ANA-02 Quartet logic: `GVS` counts only complete groups; triples reported separately.
- T-ANA-03 Mock models with known accuracies reproduce expected `acc`, `GVS` within sampling error.

**API and demo (`SQ7`)**
- T-API-01 Every endpoint in `api-spec.md` returns the documented schema (schemathesis-style checks on the OpenAPI document).
- T-API-02 ID validation and path traversal attempts return `invalid_id` / `not_found`.
- T-API-03 Replay demo loads from the static bundle with the network disabled (Playwright, offline mode).
- T-API-04 Door-flip flow: edit → new scene → gold changed flag matches Oracle 1 recomputation.

**Platform (`SQ8`)**
- T-PLT-01 **Clean-room:** fresh runner → Docker build → `make demo` health check → `make verify SEED=7 N=50` exits 0.
- T-PLT-02 Secret scan on full history is clean.
- T-PLT-03 `evacfactory --help` and every subcommand `--help` work.

## 3. Property-based tests (Hypothesis strategies generate random valid scenes)

| ID | Property | Meaning |
|---|---|---|
| P1 | Blocking an additional door never **decreases** the nearest-exit distance and never turns "unreachable" into "reachable" | Monotonicity |
| P2 | Adding an exit never **increases** the nearest-exit distance | Monotonicity |
| P3 | Wheelchair distance ≥ default distance (when both finite); wheelchair reachable ⇒ default reachable | Persona restriction |
| P4 | Rooms tile the footprint; door midpoints lie on shared walls | Geometry |
| P5 | `SceneSpec` → JSON → `SceneSpec` is identity | Serialisation |
| P6 | Removing a hazard never decreases reachability | Monotonicity |
| P7 | The set of rooms from `sk04` is a subset of rooms with no path to any exit; it contains no fire or lift rooms | Set semantics |
| P8 | Route verifier accepts the oracle's own route for every item | Self-consistency |

## 4. Metamorphic tests

| ID | Transformation | Expected effect on gold |
|---|---|---|
| M1 | Mirror the plan left-right (swap x) | Choice/number answers unchanged; `sk08` east↔west |
| M2 | Rotate the plan 90° and rotate `north_deg` accordingly | All gold unchanged |
| M3 | Rename all room labels (bijection) and update `params` | Gold unchanged (labels in `set`/`route` renamed) |
| M4 | Translate the plan inside the canvas | Gold unchanged; Oracle 2 still agrees |
| M5 | Change style (`cad` → `blueprint`) | Gold unchanged; Oracle 2 unaffected (ID-buffer is style-independent) |
| M6 | Re-render at another resolution | Gold unchanged; `G07` outcome may change |
| M7 | Toggle an irrelevant door (proved by Oracle 1) | Gold unchanged (this is the `dist` variant) |

## 5. Test data and fixtures

- `tests/golden/scene_XX.json` + `expected.json` (20 scenes; two people verify each by hand before merge).
- `tests/fixtures/bad_*.json`: overlapping rooms, door off a wall, duplicate labels, no exit, tie between exits, patch covering two elements.
- `data/samples/`: ~60 items for e2e and demo (committed).
- Mock model profiles: `perfect`, `euclid`, `always_first_option`, `random`, `abstainer`.

## 6. Manual QA checklist (run before every demo and before submission)

- [ ] `make demo` opens at `http://localhost:8000` with the `REPLAY` badge; first plan visible in <3 s.
- [ ] Ask a cached model: result card shows ✓/✗, severity, failure mode, source badge.
- [ ] Door flip (precomputed in replay): banner says the answer changed; ask again.
- [ ] Persona toggle shows the rule banner and new gold.
- [ ] Proof tab: all gate badges present; "Oracle 1 = Oracle 2 ✓".
- [ ] Variants tab: five images render; GVS chip correct.
- [ ] Results page: heatmap loads; hover shows CI.
- [ ] Validity Card matches `validity_card.json`; every command on it works.
- [ ] `make verify SEED=7 N=50` exits 0 in the Docker image.
- [ ] Wi-Fi off: demo still works.
- [ ] Backup video plays; printed card in the bag.
- [ ] `gitleaks` clean; `.env` absent from the repo; tag `v1.0.0-submission` on the right commit.
- [ ] README top section matches the actual commands.

## 7. Explicitly NOT tested (and why)

- **Cross-browser/mobile UI:** the demo runs on one laptop browser; out of scope.
- **Load/performance beyond 3 viewers:** not needed for a demo.
- **Provider SDK internals and real-model correctness:** models are the *subject* of measurement; tests use the mock adapter and a small set of recorded real responses.
- **Real-building validity of answers:** the plans are synthetic; the claim is limited to "answers are correct for the depicted plan under the stated rules".
- **Indic-script rendering quality** (Tier 2): checked manually by a native speaker, not automatically.
- **Pixel-perfect visual style:** guarded only by hash stability and the legibility gates.

## 8. Assumptions

- CI runners have enough CPU to build 50 scenes in a few minutes; otherwise the smoke `verify` uses `N=20`.
- Tesseract output is deterministic for a given image and version (pinned).
