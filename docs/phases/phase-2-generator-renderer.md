# Phase 2: Scene Generator & Renderer (Tier 0)

## Header

- **Goal (done means):** `sample_scene(base_seed, index, knobs)` returns a valid, deterministic `SceneSpec`, and `render_cad(scene, out_dir)` returns a deterministic, legible 1280-px PNG plus `render_meta`, for the Tier-0 knob set; both are fuzz-tested.
- **Squads:** **SQ1** (generator), **SQ2** (renderer). **Window:** Thu 26 – Sat 28 Nov (generator usable by Fri noon; renderer by Fri night; polish Sat). **Share:** 14%.
- **Preconditions:** Phase 1 complete (`phase-1-done`): `core/schemas.py`, `core/rng.py`, `core/constants.py`, configs, fonts, CI.
- **Specs implemented:** `generator-spec.md` §1–§9 (all of §2 `SceneSpec`, §3 knobs, §4 layout, §5 rendering, §6 labels, §7 `render_meta`, §9 determinism); `architecture.md` §5 steps 1–2 and 5; `data-model.md` §2 (`render_meta`, `overlays`); `testing.md` §2 T-GEN-01…04, T-RND-01…03; `edge-cases.md` EC-01…EC-17.
- **Out of this phase (Phase 7):** `ring` archetype, `blueprint`/`sketch` styles, degradation levels 1–2, ablation patch drawing, extinguisher counts, Tier-2 knobs.

## Task breakdown

### A. Generator (SQ1)

1. **`families/evac/knobs.py`**
   - `class EvacKnobs(Knobs)`: validators for every range in `generator-spec.md` §3; `tier_of(knobs) -> int` (0 if only Tier-0 values; 1 if `ring`/`blueprint`/`sketch`/degradation 1–2/`n_extinguishers>0`; 2 if `poster`/degradation 3/`hi`/`ta`); `audited_of(knobs) -> bool` (false iff Tier-2). Out of range → `InvalidKnob(field, value)` (maps to `invalid_knob`).
   - `sample_knobs(rng, band: Band | None, tier: int) -> EvacKnobs`: draws from `configs/knobs.default.yaml` ranges, biased by band (easy: `n_rooms` 6–12, `loop_density` 0–0.2, `clutter` 0–1; medium: 12–22, 0.2–0.5, 1–2; hard: 22–40, 0.4–1.0, 2–3).
   - `scene_difficulty(knobs) -> float` per `generator-spec.md` §3 formula (scene-level part; `degradation` clamped to 2).
2. **`families/evac/archetypes.py`** (Tier 0: `double_loaded`, `cross`)
   - `@dataclass(frozen=True) class Rect: x0:int; y0:int; x1:int; y1:int` with `.w`, `.h`, `.area`.
   - `double_loaded(W:int, H:int, rng) -> tuple[list[Rect], list[Rect]]` returns `(corridors, free_rects)`: one horizontal corridor of height drawn from `CORRIDOR_WIDTH_CELLS` centred within ±20% of the vertical middle; free rects above and below.
   - `cross(W,H,rng)`: one horizontal + one vertical corridor crossing; four free quadrants; corridors split into corridor rooms at the crossing so each is a rectangle.
   - `ARCHETYPES: dict[str, Callable]` registry (Phase 7 adds `ring`).
3. **`families/evac/layout.py`**
   - `footprint(n_rooms:int, rng) -> tuple[int,int]`: `area ≈ n_rooms × U(90,160) + corridor allowance`; aspect `U(1.0,2.2)`; clamp `W≤200, H≤140, min(W,H)≥36`.
   - `guillotine(rect: Rect, quota:int, rng) -> list[Rect]`: split along the longer side at a random cut keeping both sides ≥ `MIN_ROOM_CELLS` in each dimension, recurse until `quota` leaves; raise `LayoutError("quota")` if impossible.
   - `build_rooms(knobs, streams) -> list[Room]`: pick archetype (`knobs.archetype` or sampled from `streams.layout`), allocate quotas proportional to free-rect area, call `guillotine`, assign ids `R01…` in **sorted order by `(y0, x0)`** (determinism), kinds `corridor`/`room` (stairs, lift, lobby assigned in step 5); retry ≤20 times using a **fixed-size random pool per attempt** (draw `POOL=512` uniforms once per attempt so the stream position does not depend on rejections); final count must be `n_rooms ± 1`, else `GenFail("layout")`.
4. **`families/evac/doors.py`**
   - `@dataclass class Segment: a:str; b:str; orient:Literal["h","v"]; line:int; t0:int; t1:int` and `shared_segments(rooms) -> list[Segment]` (integer interval intersection of adjacent rectangles; sorted).
   - `place_doors(rooms, knobs, rng) -> list[Door]`: (i) one door from each non-corridor room to an adjacent corridor, else to its largest-boundary neighbour; (ii) `opening` doors (width 3, never blocked) at corridor–corridor junctions; (iii) loops: each remaining eligible segment between non-corridor rooms gets a door with probability `loop_density * 0.5`; door width from `{2,3}` (70/30), `kind` `single`/`double`, `swing` ∈ `{a_side,b_side,none}` (`none` for `opening`); each door ≥1 cell from segment ends and ≥2 cells from another door on the same wall (EC-02, EC-03); ids `D01…` in sorted order by `(orient, line, t0)`.
   - `place_exits(rooms, doors, knobs, rng) -> list[Door]`: choose `n_exits` perimeter segments adjacent to rooms/corridors spread over ≥ `min(n_exits,3)` sides where possible (EC-06); labels `A…E`; `step_free ~ Bernoulli(0.5)` and force at least one `True` if `n_exits ≥ 2`; `b="OUT"`.
5. **`families/evac/hazards.py`**: `assign_special_rooms(rooms, knobs, rng)` (sets `kind="stair"` for `n_stairs` rooms ≥6×6 adjacent to a corridor; `kind="lift"` if `knobs.lift`; one `lobby` if any room touches an exit), `assign_hazards(rooms, knobs, rng, protected_ids)` (`hazard="fire"` only on `room`/`lobby`, never `protected_ids` = start room), `assign_blocked(doors, knobs, rng)` (not `opening`; may include exits).
6. **`families/evac/markers.py`**: `place_start(rooms, rng) -> Marker` (cell centre `(i+0.5,j+0.5)` in an eligible room, ≥2 cells from walls and ≥2 from any door midpoint: EC-05); `place_extinguishers(rooms, n, rng)` (≥3 cells apart; Tier 1 usage).
7. **`families/evac/labels.py`**: `assign_labels(rooms, knobs, rng)` using `configs/legend_vocab.yaml` vocabulary (§6): `Room N`, `Office N`, `Store N`, `Kitchen`, `Toilet N`, `Plant Room`, `Lobby`, `Stairs`, `Lift`, `Corridor C#`; unique numbers per prefix; unique labels guaranteed.
8. **`families/evac/scene.py`**
   - `sample_scene(base_seed:int, index:int, knobs: EvacKnobs | None = None, band: Band | None = None, tier: int = 0) -> SceneSpec`: `streams = make_streams(scene_seed(base_seed,index))`; knobs from `sample_knobs` if None; rooms → doors → exits → special rooms → hazards → blocked → start marker → labels → `legend_items = compute_legend_items(scene)` → set `north_deg` from knobs, `tier`, `audited`, `config_hash`; call `scene.invariant_violations()`; non-empty ⇒ resample (≤20 attempts with the next pool) else raise `GenFail("invariants")`.
   - `compute_legend_items(scene) -> list[str]` exactly the legend ids present (`generator-spec.md` §5), plus `scale_bar`, `north_arrow`.
   - `class EvacPlugin` implementing `Plugin.knobs_model`, `sample_scene`, `render`; register: `REGISTRY["evac"] = EvacPlugin` in `families/evac/__init__.py`.

### B. Renderer (SQ2)

9. **`families/evac/render/symbols.py`**: one function per legend id operating on a Pillow `ImageDraw` in 2× space: `draw_open_door`, `draw_blocked_door` (red `#C62828` bar + white ✕ drawn as two strokes, never a font glyph), `draw_exit` (green `#2E7D32` block, circled letter, outward arrow), `draw_exit_steps` (three stacked bars), `draw_exit_ramp` (wedge), `draw_fire_room` (red diagonal hatch, flame polygon), `draw_you_are_here` (blue `#1565C0` disc + crosshair), `draw_stairs` (tread lines), `draw_lift` (square + diagonals), `draw_extinguisher`, `draw_assembly_point`, `draw_scale_bar` (ticks 0, 5, 10 m), `draw_north_arrow(angle_deg)`. Colour constants in `render/palette.py`.
10. **`families/evac/render/cad.py`**
    - `class RenderTooDense(Exception)`; `@dataclass class RenderResult: image_path: Path; render_meta: RenderMeta`.
    - `compute_layout_px(scene, resolution_long_side) -> PxLayout` (`px_per_cell = floor(plan_px_long / max(W,H))`, plan origin, legend strip height ≈12%); raise `RenderTooDense` if at the 1024-normalised size wall stroke <`MIN_WALL_PX`, door gap <`MIN_DOOR_GAP_PX` or label height <12 px (EC-09).
    - `render_cad(scene, out_dir, *, resolution_long_side=None) -> RenderResult`: draw floors, corridors (#F0F0F0), walls (thickness `max(MIN_WALL_PX*2, round(0.30*px_per_cell))` at 2×), door gaps and arcs, stair/lift/fire rooms, clutter, labels, markers, legend, scale bar, north arrow; downscale with `Image.LANCZOS`; save PNG with `compress_level=6`, no metadata, **name = sha256 of bytes** under `images/<sha[:2]>/<sha>.png` when `out_dir` is a build dir (content-addressed) or the given path in tests.
    - `place_clutter(scene, layout, rng) -> list[Box]`: levels 0–3 densities (1 per 60 / 35 / 20 cell²); glyph kinds desk/table/circle; rejection sampling (30 tries) excluding door gaps, swing arcs, labels, markers, other glyphs (EC-11).
    - `place_labels(scene, layout, rng, referenced_ids: set[str]) -> list[LabelBox]`: label at room centre or the largest free area; referenced rooms **always** labelled; others skipped when `label_density==0`; text height ≥12 px at 1024 normalisation (EC-10).
11. **`render/meta.py`**: `build_render_meta(scene, layout, label_boxes, clutter_boxes, image_sha256, size) -> RenderMeta` with `elements[].bbox_px` for every door/room/marker, `legend_items`, `px_per_cell`, `plan_origin_px`, `degradation={"level":0,"params":{}}`, `render_version="1.0"`; `visible_frac` left `None` (filled by G04 in Phase 4).
12. **`render/overlay.py`**: `draw_overlay(image_path, render_meta, evidence_ids, route_polyline_px=None, model_exit_id=None) -> Path` (evidence boxes in orange, gold route green, model-chosen exit red); route from Oracle 1 comes in Phase 3, so here the function takes the polyline as an argument.
13. **`render/degrade.py`**: `apply_degradation(img, level, rng)` that returns the image unchanged for `level==0` and raises `NotImplementedError` otherwise (filled in Phase 7).
14. **`scripts/contact_sheet.py`**: renders 24 random scenes (`--seed`, `--band`) into one PNG grid for human review; used for the visual QA step.

### C. Tests (named)

- `tests/unit/test_knobs.py::test_out_of_range_raises_invalid_knob`, `::test_tier_and_audited_rules`, `::test_scene_difficulty_formula`, `::test_band_sampling_ranges`.
- `tests/unit/test_layout.py::test_rooms_tile_footprint`, `::test_min_room_dimension`, `::test_retry_pool_fixed_draws`.
- `tests/unit/test_doors.py::test_door_on_shared_wall`, `::test_door_margin_from_ends`, `::test_no_overlapping_doors_on_wall`, `::test_every_room_has_door`, `::test_exit_labels_unique_and_on_perimeter`, `::test_at_least_one_step_free_exit`.
- `tests/unit/test_scene.py::test_scene_deterministic_bytes` (two calls, identical `canonical_json`; T-GEN-01), `::test_substreams_independent` (changing `clutter` does not change rooms/doors; T-GEN-04), `::test_legend_items_exact`, `::test_start_marker_constraints`, `::test_hazard_only_on_room_or_lobby`.
- `tests/property/test_scene_invariants.py::test_invariants_hold_for_random_seeds` (Hypothesis, 200 examples fast profile).
- `tests/unit/test_render.py::test_render_hash_stable` (T-RND-01), `::test_meta_boxes_inside_canvas`, `::test_legend_matches_meta` (T-RND-03), `::test_min_stroke_at_1024` (T-RND-02 on 50 scenes), `::test_render_too_dense_raised`, `::test_referenced_labels_always_drawn`, `::test_clutter_avoids_doors`.
- `tests/fuzz/test_generation_fuzz.py::test_gen_fail_rate_under_5pct` (10,000 seeds generation only; marked `slow`, run nightly and once manually today).

## Real-world engineering concerns

- **Determinism:** sorted iteration everywhere; fixed random pool per attempt; no `set` iteration order; Pillow drawing at fixed supersample; PNG saved without timestamps. Verify across two machines before merging.
- **Performance:** target ≤1.5 s per scene incl. render; profile `place_clutter` and label placement first; vectorise occupancy checks with numpy grids; no per-pixel Python loops.
- **Memory:** 2× supersampled 2048-px canvases are ~48 MB each; release images promptly; cap workers in Phase 6.
- **Failure handling:** `GenFail`/`RenderTooDense` are *expected* outcomes carried to the yield funnel (reason codes `GEN_FAIL`, `RENDER_TOO_DENSE`), never swallowed silently or turned into crashes.
- **Logging:** generator logs `(base_seed, index, attempt, reason)` at DEBUG on every retry so SQ10 can analyse failure modes.

## Definition of done

- [ ] 10,000-seed fuzz: **zero** scenes with invariant violations; `GEN_FAIL` rate < 5% at default knobs.
- [ ] Same `(base_seed, index, knobs)` ⇒ byte-identical `SceneSpec` JSON and identical image SHA-256 on two different machines.
- [ ] 200 random default-knob scenes render at 1280 px with **≥95%** not raising `RenderTooDense`; median render time ≤1.5 s on a laptop CPU.
- [ ] `render_meta.legend_items == scene.legend_items` for all 200; all `bbox_px` inside the canvas.
- [ ] `scripts/contact_sheet.py` sheet (24 scenes, two bands) reviewed and signed off by SQ1, SQ2 and SQ10 in the PR: no overlapping labels, doors visible, legend correct.
- [ ] All tests named in section C pass in CI; `make lint` green.

## Risks and blockers

| Risk | Mitigation |
|---|---|
| Guillotine fill rarely hits `n_rooms` | Allow ±1; proportional quotas; fall back to a larger footprint; track `GEN_FAIL` rate hourly |
| Label/clutter placement is slow or leaves overlaps | Cap tries; for non-referenced rooms skip labels/clutter rather than fail; referenced rooms always labelled |
| Symbols ambiguous (blocked vs open) | Legend always drawn; SQ10 reviews glyph discriminability on the contact sheet; adjust before Phase 3 consumes it |
| Non-determinism from Pillow versions | Pin via `uv.lock`; same image in CI and Docker |
| SQ2 blocked waiting for SQ1 | SQ2 starts from hand-written `SceneSpec` JSON fixtures in `tests/golden/` (created in Phase 3 but SQ2 may draft three today) |

## Time budget

14% of build effort. SQ1: Thu–Fri; SQ2: Thu spike, Fri full, Sat polish. **Cut first:** swing arcs, clutter level 3, `cross` archetype polish (keep `double_loaded` only if desperate), `place_assembly_point`, `scripts/contact_sheet.py` extras. **Never cut:** determinism, legend, referenced-label rule, `render_meta`.

## Handoff

Phase 3 (questions) and Phase 4 (verification) can assume: `sample_scene` and `render_cad` are stable, `SceneSpec`/`RenderMeta` shapes are as in `generator-spec.md`, labels are unique, legend/meta are consistent, `REGISTRY["evac"]` returns `EvacPlugin`. **Tag:** `phase-2-done` (Sat 28 Nov); a preview tag `phase-2-preview` on Fri night lets Phase 3/4 start on real scenes.

## Assumptions

- Only two archetypes in Tier 0 (spec lists three; `ring` moved to Tier 1 by the re-base, `generator-spec.md` §3 patched).
- `EvacKnobs` extends the shared `Knobs` model; Gauge uses its own knobs model (Phase 10).
- `RenderMeta.visible_frac` is filled later by the visibility gate, not by the renderer (as in `generator-spec.md` §7).
