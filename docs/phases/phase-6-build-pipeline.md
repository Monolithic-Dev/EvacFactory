# Phase 6: Build Pipeline & Tier 0 Freeze

## Header

- **Goal (done means):** `evacfactory build` produces a complete, verified, hashed build directory (scenes, items, images, ID-buffers, overlays, render_meta, rejections, gates summary, manifest); `evacfactory verify` re-checks it offline with no keys; the funnel is reported; `data/samples/` exists; **Tier 0 is frozen** (tag `tier0-freeze`, Mon 30 Nov evening).
- **Squads:** **SQ8** (lead, orchestration and CLI), **SQ3** and **SQ4** (stage adapters), **SQ6** (funnel report), **SQ2** (artifact writing). **Window:** Sun 29 Nov (afternoon) – Mon 30 Nov. **Share:** 6%.
- **Preconditions:** Phases 2, 3, 4 complete (`phase-2-done`, `phase-3-done`, `phase-4-done` including the Oracle 2 kill check) and the Phase 5 pilot decision recorded (`reports/pilot.md`). Schemas `SceneSpec`/`Item` are frozen **v1.0** on Sun 29 Nov evening.
- **Specs implemented:** `architecture.md` §5 (key flow, steps 1–7); `data-model.md` §2 (build directory), §3, §6 (validation rules), §7 (sizes); `validation-gates.md` §2 (yield funnel), §5 (`verify` semantics); `api-spec.md` §3 (`build`, `verify`, Makefile mapping); `distribution.md` §1 (samples); `testing.md` §2 T-PLT, §1 e2e; `edge-cases.md` EC-40, EC-44, EC-47.

## Task breakdown

### A. Schema freeze (Sun 29 Nov, 18:00)
1. SQ1/3/4/5 review `core/schemas.py` against `docs/data-model.md` one last time using the pilot outputs; any mismatch is fixed in **one** PR; then set `core/version.py::SCHEMA_STATUS = "v1.0"` and tag `schema-v1.0`. After this, schema changes require SQ8 lead approval plus a `schema_version` bump and `migrate_*` function (`data-model.md` §8).

### B. Orchestration (`src/evacfactory/pipeline.py`)
2. **Data structures:** `@dataclass class SceneOutcome: scene_id; scenes: list[SceneSpec]; items: list[Item]; rejections: list[Rejection]; files: list[Path]`.
3. **`process_scene(args: ProcessArgs) -> SceneOutcome`** (top-level function, picklable for `ProcessPoolExecutor`): per scene index —
   1. `sample_scene(base_seed, index, knobs, band, tier)`; on `GenFail` return a `GEN_FAIL` rejection.
   2. `Sampler.plan_skills` and `build_group` for each skill (Phase 3), producing `orig` items.
   3. `render_cad(scene, build_dir)` (+ `degrade` if level >0 after Phase 7); `RenderTooDense` → `RENDER_TOO_DENSE` rejection.
   4. `rasterize(...)` ID-buffer via Phase 4 `verify/oracle2/idbuffer.py`, saved under `idbuf/`.
   5. `render_overlay` for each item using Oracle 1's `best_route` polyline (convert door midpoints to px with `render_meta`).
   6. `run_item_gates(GateContext(...))`; failing items become `Rejection(item_id, gate, reason_code, value)`; passing items get `item.gates` and `item.oracle` filled (from G06) and `evidence.min_visibility` set from G04.
4. **`build(...)`** (called by `cli.py build`)
   - Signature: `build(family, base_seed, n, tier, out_dir, workers=0, skills=None, config=None, no_twins=False, no_verify=False, max_resample_rounds=3) -> BuildReport`.
   - Steps: create `out_dir` structure per `data-model.md` §2; write `build_config.json` (`base_seed`, `n`, `tier`, knob config hash, `generator_version`, `render_version`, Tesseract version); map `process_scene` over indices with `concurrent.futures.ProcessPoolExecutor(max_workers=workers or os.cpu_count())`, **collecting results in index order** (deterministic file contents regardless of worker scheduling); append to JSONL via `write_jsonl` in chunks of 50 scenes.
   - **Build-level gates** `run_build_gates(items, scenes, build_dir)` (G08, G09, G12); if `G08` returns "need_more" instructions, run up to `max_resample_rounds` additional scene batches (indices continue after `n`, `index` stays deterministic) until quotas are met or rounds are exhausted (then record `BALANCE_FAIL` in the summary and continue).
   - **Funnel:** counters per stage in `gates/summary.json`: `generated, G01, G02, G03, G04, G05, G06, G07, G09, G08, final` plus `top_rejections` (Counter), `items_per_hour`, wall time; also `render_failures`, `gen_fail`.
   - **Manifest:** after all files are written, compute `sha256_file` for every file under `out_dir` (except `MANIFEST.json`), write `MANIFEST.json` as `{"build_id","commit","files":{"relative/path":"sha256:…"},"build_config_sha":"…"}`.
   - **Sidecar index:** `items.index.json` mapping `item_id → byte offset` into `items.jsonl` (for the API in Phase 8).
5. **`verify_build(build_dir, sample=0, strict=False) -> VerifyReport`**
   - (1) check every file hash against `MANIFEST.json`; (2) re-run G01, G03, G06, G07, G09, G12 (G04/G05 on a sample of `sample` items unless `--strict`); (3) re-run Oracle 1 and Oracle 2 for all items and compare with stored gold; (4) recompute `B03`, `B04`, `B08`; (5) return a report; the CLI exits `EXIT_GATE_FAIL` (1) if any check fails and prints failing gate + item ids. **No network, no keys.**
6. **CLI wiring (`cli.py`):** `build` → `pipeline.build` with all options of `api-spec.md` §3 (`--workers`, `--skills`, `--no-twins` (ignored until Phase 7), `--config`, `--tier`, `--out`); `verify` → `pipeline.verify_build`; progress bar (`typer.progressbar`) and a final one-line summary `"b0007-t1: 400 scenes → 1,043 items (final) | funnel … | 18.4 min"`.

### C. Makefile and samples
7. **`Makefile`**:
   - `generate`: `uv run evacfactory build --family evac --seed $(SEED) --n $(N) --tier 1 --out data/builds/b$(shell printf %04d $(SEED))-t1`
   - `verify`: build to `$(shell mktemp -d)` with the same seed/N, then `evacfactory verify --build <dir> --strict`, then remove the temp dir.
   - `demo`: placeholder until Phase 8 (prints "demo available after Phase 8").
8. **`scripts/make_samples.py`**: `--build data/builds/b0007-t1 --n 60 --seed 123 --out data/samples` draws a **stratified random sample** (skill × band, seeded; **not** cherry-picked), copies items, scenes, images, overlays, `render_meta`, writes `data/samples/INDEX.json` and `README.md` (states the seed and sampling rule). Commit `data/samples/` (≈15 MB; stay under repository limits).

### D. Tests (named)
- `tests/e2e/test_build_verify.py::test_build_small_then_verify_passes` (build `--seed 1 --n 20 --tier 0`, then `verify --strict` exits 0).
- `tests/e2e/test_build_verify.py::test_verify_detects_tampered_file` (change one byte of an image; verify exits 1 and names the file; EC-44).
- `tests/e2e/test_build_verify.py::test_build_deterministic_hashes` (two builds with the same inputs and different `--workers` produce identical `MANIFEST.json`; run on Linux and macOS in CI matrix).
- `tests/unit/test_pipeline.py::test_process_scene_gen_fail_records_rejection`, `::test_results_collected_in_index_order`, `::test_funnel_counts_monotonic`, `::test_manifest_covers_all_files`.
- `tests/unit/test_makefile.py::test_make_verify_exits_zero` (marked `slow`; N=5).
- `tests/e2e/test_samples.py::test_samples_are_stratified_and_reproducible`.

### E. Tier 0 freeze (Mon 30 Nov, evening)
9. Checklist PR `chore: tier0-freeze` that: runs `make generate SEED=7 N=100` and `make verify SEED=7 N=100`; updates `docs/` for any deviation found; lists frozen files (all in `core/`, `families/evac/{scene,layout,doors,render/cad,questions/sk01…sk07}`, `verify/gates/g01…g09,g12`, `verify/oracle2`) in `docs/freeze.md`. Changes to frozen files after the tag require an issue labelled `freeze-exception` and approval from the squad lead + SQ10. Tag `tier0-freeze`.

## Real-world engineering concerns

- **Determinism under parallelism:** results are gathered in index order; random streams depend only on `(base_seed, index)`; file names are content-addressed so concurrent writes of identical bytes are harmless (use `os.replace` for atomic placement).
- **Resource limits:** each worker may use ~100 MB peak; default `workers = min(cpu_count, 8)`; `--workers 1` must always work for debugging.
- **Crash safety:** write JSONL in chunks via temp-file + rename; if the build is interrupted, `build --resume` is **not** supported (builds are cheap); the next run overwrites a fresh directory and refuses to write into a non-empty one without `--force`.
- **Disk:** expect ≈0.8 GB for 400 scenes with twins (Tier 1); check free space ≥3 GB at start and fail early.
- **Observability:** `data/logs/build-<id>.jsonl` with per-scene timings and outcomes; the funnel is printed at the end and saved.
- **Idempotency:** `build` with the same inputs yields identical bytes; `verify` is read-only.

## Definition of done

- [ ] `make generate SEED=7 N=100` finishes in under 15 minutes on an 8-core laptop and writes every file listed in `data-model.md` §2 (except twins and Tier 1 items).
- [ ] `make verify SEED=7 N=50` exits **0** from a clean clone and prints the funnel; the same command on a build with one corrupted byte exits **1** naming the file.
- [ ] Two builds of `--seed 7 --n 20` with `--workers 1` and `--workers 8` have byte-identical `MANIFEST.json`.
- [ ] Funnel counts are monotone non-increasing across stages; `GEN_FAIL` < 5% and `RENDER_TOO_DENSE` < 5% at default knobs; final item yield per scene ≥1.2 (Tier-0 skills).
- [ ] `data/samples/` committed with 60 stratified items, `INDEX.json` and README stating the sampling seed.
- [ ] `docs/freeze.md` committed; tags `schema-v1.0` (Sun) and `tier0-freeze` (Mon) pushed.
- [ ] CI green including the Linux/macOS determinism matrix; nightly `verify200` job now runs `make verify SEED=1 N=200`.

## Risks and blockers

| Risk | Mitigation |
|---|---|
| Yield per scene too low (many rejections) | Read the funnel's top reasons; relax **knobs** (not gates) where the generator is producing infeasible scenes; adjust sampler quotas; never loosen a gate threshold to raise yield |
| Build too slow | Profile with `--workers 1` on 10 scenes; cache `rasterize` outputs; reduce OCR crops to referenced labels only |
| Process pool pickling errors | Keep `process_scene` top-level; pass plain dataclasses; avoid lambdas |
| G08 resampling loop never converges | Cap at 3 rounds; record the unmet quotas in `gates/summary.json` and the Validity Card |
| Freeze arrives with known bugs | Use the freeze-exception process; log known issues in `docs/known-issues.md` instead of silent edits |

## Time budget

6% of build effort (≈1 day elapsed across Sun/Mon). **Cut first:** macOS CI leg, `items.index.json` (API can scan JSONL), `--config` override, progress bar. **Never cut:** manifest hashing, `verify`, deterministic ordering, funnel.

## Handoff

Phase 7 can assume `build` and `verify` work end to end for Tier 0, new stages (twins, new gates, styles) plug into `process_scene` in a defined place (after step 3 for twins; `run_item_gates` list for new gates). Phase 8 can assume `data/samples/`, `items.index.json` and `MANIFEST.json`. Phase 9 can assume reproducible build commands. **Tags:** `schema-v1.0`, `tier0-freeze` (Mon 30 Nov), `phase-6-done`.

## Assumptions

- `--tier 1` in the `generate` target builds Tier-1 content once Phase 7 lands; until then Tier-1 options are ignored with a warning.
- The `BuildReport`/`VerifyReport` dataclasses are introduced by this plan; their fields mirror `gates/summary.json`.
