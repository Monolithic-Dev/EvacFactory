# Phase 4: Independent Verification (Oracle 2, gates, baselines)

## Header

- **Goal (done means):** For Tier-0 items, `run_item_gates(ctx)` runs gates `G01–G07` and `run_build_gates(items)` runs `G08, G09, G12`; Oracle 2 derives answers **from pixels** and agrees with Oracle 1 on the golden scenes (100%) and on ≥95% of 1,000 random Tier-0 items; baselines `B03_euclid_nearest`, `B04_majority_prior`, `B08_random` are computed; the import-linter independence contract is enforced.
- **Squads:** **SQ4** (all code) with **SQ10** (red team: fuzz and mutation tests). SQ4 authors **must not** be the authors of `families/evac/oracle/**` and must not read it.
- **Window:** Fri 27 – Sun 29 Nov (ID-buffer and extraction Fri; solver and gates Sat; kill check Sun). **Share:** 12%.
- **Preconditions:** Phase 1 done; `tests/golden/` from Phase 3 task 1 (Fri morning); Phase 2 preview for real `RenderMeta` (Fri night). Until then SQ4 builds from golden `SceneSpec` fixtures and a synthetic `RenderMeta` (`px_per_cell`, `plan_origin_px`).
- **Specs implemented:** `question-oracle-spec.md` §6 (Oracle 2 inputs, encoding, pipeline, agreement rule, what it proves); `validation-gates.md` §1–§3, §5; `architecture.md` §3 (independence rule); `data-model.md` §3 (`gates`, `oracle`); `testing.md` §2 T-O2-01…04, T-GATE-01, T-BASE-01, P4; `edge-cases.md` EC-24, EC-25.
- **Deferred to Phase 7:** gates `G10`, `G11`; `abl` possible-worlds logic; baselines `B01`, `B02` (need harness), `B05–B07`.

## Task breakdown

### A. Oracle 2 (`src/evacfactory/verify/oracle2/`) — written from `question-oracle-spec.md` §6 only
1. **`idbuffer.py`** (numpy only; may import `core` and `PIL.Image` for saving; **no** imports from `families/evac/render` or `oracle`):
   - Class-code constants `CLS_ROOM=1, CLS_CORRIDOR=2, CLS_STAIR=3, CLS_LIFT=4, CLS_WALL=5, CLS_DOOR_OPEN=6, CLS_DOOR_BLOCKED=7, CLS_EXIT_OPEN=8, CLS_EXIT_BLOCKED=9, CLS_MARKER_START=10, CLS_MARKER_EXT=11, CLS_PATCH=12`; flag bits `FLAG_FIRE=1, FLAG_EXIT_STEPS=2`.
   - `class ElementIndex`: `from_scene(scene) -> ElementIndex` assigns 16-bit indices in sorted id order for rooms, doors, markers; `lookup(idx) -> (kind, id)`.
   - `rasterize(scene, px_per_cell: float, origin_px: tuple[int,int], size_px: tuple[int,int]) -> tuple[np.ndarray, np.ndarray]` returns `idbuf (H,W,3 uint8)` and `flags (H,W uint8)`; draw rooms (class by kind), then walls (thickness = `max(2, round(0.30*px_per_cell))`, **same rule as the spec** `generator-spec.md` §5 but re-implemented here), then doors (gap pixels overwrite walls with the door class), exits, markers, and, if `scene.patch`, the patch rectangle (class 12) over the target element's bbox + `margin_cells` (`flags` untouched).
   - `save_idbuf(idbuf, flags, path_base)` writes `<sha>.png` and `<sha>_flags.png` (content-addressed under `idbuf/`).
2. **`extract.py`**
   - `@dataclass class Structure: rooms: dict[str, RoomPx]; doors: dict[str, DoorPx]; start_px: tuple[float,float]; px_per_cell: float; unknown: set[str]`.
   - `extract_structure(idbuf, flags, px_per_cell, element_index) -> Structure`: `scipy.ndimage.label` on room-class pixels (classes 1–4) → one component per room (walls class 5 separate rooms); door components for classes 6–9 (connected, 8-neighbourhood); for each door component, dilate by 1 px and intersect with room components to find the two adjacent rooms (or one room + outside for exits); door midpoint = pixel centroid; start = centroid of class 10; fire from `flags & FLAG_FIRE` majority per room; `exit_steps` from `flags & FLAG_EXIT_STEPS`; `unknown` = elements whose pixels are covered by class 12.
3. **`graph2.py`**: `build_sparse_graph(structure, persona, overrides=None) -> tuple[csr_matrix, dict]` re-implementing the routing rules independently (nodes: start + door midpoints; edges inside each allowed room; weights in metres = pixel distance ÷ `px_per_cell` × `CELL_M`); persona filter via class codes/flags.
4. **`solve2.py`**: `solve(structure, skill_id, persona, params) -> Answer` for Tier-0 skills using `scipy.sparse.csgraph.dijkstra`; `sk01` (finite distance exists), `sk02/06/07` (argmin exit label), `sk04` (rooms with no path; fire/lift excluded; labels via `params["labels_by_room"]` passed from the item, which is the only spec-derived text input).
5. **`compare.py`**: `compare_answers(skill_id, answer_type, a1, a2) -> CompareResult(agree: bool, detail: dict)` per the agreement rule in `question-oracle-spec.md` §6 (exact for choice/yes_no/set; numeric tolerance `max(O2_NUM_TOL_ABS_M, O2_NUM_TOL_REL*a1)`; route handled in Phase 7).
6. **`__init__.py`**: `class Oracle2Impl` implementing the `Oracle2` protocol with `answer_for_item(item, scene, render_meta) -> Answer` (loads/creates the ID-buffer via `rasterize`, extracts, solves). Returns `(answer, o2_version=git_short_hash())`.

### B. Gates (`verify/gates/`) — each file defines `class Gxx(Gate)` and a module-level instance `GATE`
7. **`registry.py`**: `ITEM_GATES = [G01, G02, G03, G04, G05, G06, G07]` order fixed; `run_item_gates(ctx: GateContext, *, stop_on_fail: bool = True) -> dict[str, GateResult]`; `BUILD_GATES = [G08, G09, G12]`; `run_build_gates(items, scenes, build_dir) -> dict[str, GateResult]`; `reason_codes: dict[str,str]` for the rejection log.
8. **`g01_schema.py`**: `check(ctx)` calls `scene.invariant_violations()`; passes iff empty; reason `SCHEMA_FAIL`.
9. **`g02_precondition.py`**: re-calls the item's skill `preconditions` on the stored scene (skill looked up by `item.skill_id` via the plugin registry); reason `PRECOND_FAIL`.
10. **`g03_margin.py`**: recomputes best/runner-up from **Oracle 2's** distances (not Oracle 1) and applies `max(MARGIN_ABS_M, MARGIN_REL*best)`; `sk05`/`sk11` extended in Phase 7; reason `MARGIN_FAIL`. (Using Oracle 2 here is deliberate: the margin is checked in a second implementation.)
11. **`g04_visibility.py`**: for every `evidence.elements` id, `visible_frac = visible_pixels / element_pixels` where visible = element pixels in the ID-buffer **minus** pixels covered by `label_boxes`, `clutter_boxes` and `patch`; writes values back into the sidecar `render_meta` file (`elements[].visible_frac`); also compares `legend_items` with `scene.legend_items` and checks the legend symbols required by the question; passes iff all ≥ `VIS_MIN`; reasons `VIS_FAIL`, `LEGEND_MISMATCH`.
12. **`g05_ocr.py`**: crop each referenced `label_box` (exit letters, referenced room labels) from the **final** image with 4 px padding; `pytesseract.image_to_string(crop, config="--psm 7")`; `nled(a,b)` normalised Levenshtein (own implementation in `verify/gates/text.py`, tested); pass iff ≤ `OCR_MAX_NLED` for all; reason `OCR_FAIL`. **Tuning (Sat 28 Nov):** run on 200 items, inspect failures, adjust crop padding/psm only (not the threshold), then freeze.
13. **`g06_oracle_agree.py`**: runs `Oracle2Impl.answer_for_item`, compares with `item.oracle.o1_answer` via `compare_answers`; writes `o2_answer`, `agree`, `o2_version` into `item.oracle`; reason `O2_DISAGREE`.
14. **`g07_min_stroke.py`**: downscale the image to 1024 px long side; measure wall thickness (median run-length of wall-class pixels in the ID-buffer scaled the same way), door gap width (min over doors) and label height (min over `label_boxes`); pass iff ≥ 2 px, ≥ 8 px, ≥ 12 px; reason `STROKE_FAIL`.
15. **`g08_balance.py`** (build level): per skill, `scipy.stats.chisquare` of gold-class counts vs the target proportions, same for gold-option position; plus quota checks (decoy ≥50% in medium/hard for exit skills; persona-sensitive ≥50% for `sk06`; `ANS_NO_EXIT` caps); returns `GateResult` per skill and an **instruction dict** `{skill: {"need_more": [...]}}` for the resampling loop in Phase 6; reason `BALANCE_FAIL`.
16. **`g09_dedup.py`** (build level): `networkx.weisfeiler_lehman_graph_hash(G, node_attr="a", edge_attr="b", iterations=WL_ITER)` on a graph built **from the scene spec** with node attrs `kind|hazard|exit` and edge attr `blocked`; unique per `(skill_id, style)`; `imagehash.phash` Hamming > `PHASH_HAMMING_MAX` between different scenes of the same style; reasons `DUP_STRUCT`, `DUP_PHASH`.
17. **`g12_determinism.py`** (build level): re-render 20 random items (seeded by build id) and compare SHA-256; re-run Oracle 1 on 200 items and compare; reason `NONDETERMINISM`.

### C. Baselines (`verify/baselines/`)
18. **`b03_euclid_nearest.py`**: `answer(item, scene)` = `item.shortcut.euclid_nearest` recomputed from the spec; `evaluate(items) -> BaselineResult` (accuracy per skill/band, Wilson CI via `analysis/stats.py::wilson_ci` — create `analysis/stats.py` now with `wilson_ci(k,n,alpha=0.05)` and `clopper_pearson_upper(d,n,alpha=0.05)`; SQ6 extends it later).
19. **`b04_majority_prior.py`**: majority class per skill from the training build when available, else from the evaluated build; also "always first option" and "always last option".
20. **`b08_random.py`**: expected accuracy under uniform choice (analytic) and a seeded simulation.
21. `BaselineResult` written to `baselines/<Bxx>.json` by Phase 6; here the functions return objects.

### D. Red team (SQ10, in parallel)
22. **`tests/fuzz/run_fuzz.py`**: `python tests/fuzz/run_fuzz.py --seeds 0:10000 --stage generation` and `--stage full --seeds 0:1000` (generation → render → Oracle 1 → Oracle 2 → gates) prints yield per gate, `O2_DISAGREE` rate and writes `reports/redteam_log.md` (appended). Wire into `nightly.yml` job `fuzz`.
23. **Mutation tests (`tests/property/test_oracle_mutations.py`)** (T-O2-04): monkeypatch Oracle 1 to ignore `blocked` and assert `G06` flags ≥95% of affected items; monkeypatch the renderer's door positions by one cell (using a test-only subclass) and assert `G06` or `G04` flags ≥95% of affected items.

### E. Tests (named)
- `tests/unit/test_idbuffer.py::test_rasterize_classes_present`, `::test_patch_covers_target_only`, `::test_flags_fire_and_steps`.
- `tests/unit/test_extract.py::test_rooms_separated_by_walls`, `::test_door_adjacency`, `::test_unknown_elements_under_patch`.
- `tests/unit/test_oracle2.py::test_golden_scenes_agree_with_expected` (T-O2-01; must be 100%), `::test_numeric_tolerance`.
- `tests/unit/test_compare.py::test_set_exact`, `::test_choice_exact`, `::test_number_tolerance_edges`.
- `tests/unit/test_gates.py::test_each_gate_rejects_known_bad_fixture`, `::test_each_gate_accepts_known_good_fixture` (T-GATE-01; fixtures in `tests/fixtures/bad_*.json`: overlapping rooms, door off wall, duplicate labels, no exit, tie between exits, label overlapping door).
- `tests/unit/test_text.py::test_nled_known_values`.
- `tests/unit/test_import_contracts.py::test_oracle2_does_not_import_oracle1_or_renderer_or_networkx` (T-O2-03: also creates a temp module that violates the contract and asserts `lint-imports` fails).
- `tests/unit/test_baselines.py::test_b03_matches_hand_computed_golden` (T-BASE-01), `::test_b08_expected_accuracy`.
- `tests/property/test_geometry_props.py::test_p4_rooms_tile_and_doors_on_walls`.
- `tests/e2e/test_gates_smoke.py::test_gates_on_smoke_build` (runs G01–G07 on the Phase 3 smoke build and asserts ≥90% pass).

## Real-world engineering concerns

- **Independence is the product:** CI import-linter plus a convention that SQ4 never opens `families/evac/oracle/`. Disagreements are triaged by SQ10 with a third reading of the spec, not by copying code.
- **Performance:** Oracle 2 ≤0.5 s per item (target); cache `rasterize` outputs by `image_sha256`; `scipy.ndimage.label` on 1280×812 is fast; avoid Python loops over pixels.
- **Tesseract flakiness:** pinned version; OCR run with fixed `--psm`; deterministic for a given image; record the Tesseract version in `gates/summary.json`.
- **Failure handling:** a gate that raises must produce `GateResult(passed=False, reason_code="GATE_ERROR", detail={"exception":...})`, never abort the build.
- **Concurrency:** gates are pure functions of `(item, scene, render_meta, images)`; safe to run in a process pool (Phase 6).
- **Observability:** each gate returns its measured `value` (e.g. margin in metres, `visible_frac`, `nled`) so the yield funnel and reason-code Pareto can be built.

## Definition of done

- [ ] **Sun 29 Nov kill check:** Oracle 2 agrees with Oracle 1 on **≥95%** of 1,000 random Tier-0 items (`python tests/fuzz/run_fuzz.py --stage full --seeds 0:1000`) and **100%** of golden scenes. If below 95%: stop adding skills, triage with SQ10, fix, rerun.
- [ ] Median Oracle 2 time ≤0.5 s per item on a laptop.
- [ ] Every gate G01–G07, G08, G09, G12 has a known-bad and known-good fixture test passing.
- [ ] `lint-imports` fails if a dummy import from `oracle2` to `families.evac.oracle`, `families.evac.render` or `networkx` is added (proved by the test in section E).
- [ ] Mutation tests: injected Oracle 1 bug caught ≥95%; injected renderer door-shift bug caught ≥95%.
- [ ] `G05` tuned and **frozen** (commit message `chore(sq4): freeze G05 settings`) by Sat 28 Nov night.
- [ ] `B03`, `B04`, `B08` return per-skill/band accuracies on the smoke build.
- [ ] CI green; tag `phase-4-done`.

## Risks and blockers

| Risk | Mitigation |
|---|---|
| Pixel quantisation causes false disagreements on numbers or ties | Tolerance rule; margin gate prevents near-ties for choice skills; log disagreement details |
| Door/room adjacency from pixels fails when a door touches three components | Use dilation with 1 px and keep the two largest overlaps; add a fixture for it |
| OCR rejects too many good items | Tune crop/psm on 200 items; inspect false rejections; do **not** loosen the threshold to hide a rendering problem |
| SQ4 tempted to peek at Oracle 1 | CI contract plus a PR checklist line; SQ10 reviews diffs touching both areas |
| Golden fixtures late | SQ4 asks SQ3 for the first five scenes by Fri 10:00 and starts with those |

## Time budget

12% of build effort. **Cut first:** `G09` perceptual-hash part (keep the structural hash), `g12` Oracle-1 rerun (keep the render rerun), `b04` first/last-option variants. **Cut next:** `G07` label-height measurement (keep wall/gap). **Never cut:** `G06`, `G04`, `G01`, `G03`, the independence contract, the kill check.

## Handoff

Phase 6 can assume: `run_item_gates` and `run_build_gates` return `GateResult`s with reason codes and values; Oracle 2 is callable per item; `B03/B04/B08` evaluate. Phase 7 extends `solve2.py` for Tier-1 skills and adds `G10`, `G11`. Phase 9 uses `analysis/stats.py`. **Tag:** `phase-4-done` (Sun 29 Nov, after the kill check).

## Assumptions

- `G03` uses Oracle 2's distances (a deliberate second computation); if Oracle 2 yields no distance for a skill, the gate falls back to Oracle 1's and records `value.source="o1"`.
- `labels_by_room` passed to `solve` is taken from the item/scene text; it is the only non-pixel input Oracle 2 uses, documented on the Validity Card.
- Function and file names beyond those in the specs (`run_item_gates`, `Oracle2Impl`, `text.py`) are introduced by this plan.
