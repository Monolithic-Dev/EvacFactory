# Generator and Renderer Spec (`families/evac`)

Owners: **SQ1** (scene generation, knobs), **SQ2** (rendering). Consumers: SQ3 (questions), SQ4 (verification), SQ7 (demo).

## 1. Principles

1. **Truth first, picture second.** The `SceneSpec` is the truth. The renderer only depicts it.
2. **Everything is seeded.** No call to Python's global `random`. Use `numpy.random.Generator(PCG64)` streams (§9).
3. **Grid exactness.** Geometry is on a grid with `CELL_M = 0.5 m`. Rooms are axis-aligned **convex rectangles** with integer cell bounds.
4. **The image is a faithful, legible picture of the spec**, and every fact needed for a question appears in the image (legend, scale bar, labels).

## 2. `SceneSpec` (pydantic model; JSON field names are canonical)

```jsonc
{
  "schema_version": "1.0",
  "scene_id": "evac-s0007-n0042",
  "parent_scene_id": null,                 // set for twin variants
  "variant": "orig",                       // orig|flip|dist|abl|abl_ctrl (scene-level variant)
  "edit": null,                            // Edit object for flip/dist (see §8)
  "patch": null,                           // {"element_id":"D05","margin_cells":2} for abl/abl_ctrl
  "seed": 1749281023,                      // scene_seed
  "base_seed": 7, "index": 42,
  "config_hash": "sha256:…",
  "knobs": { /* Knobs, §3 */ },
  "grid": {"cell_m": 0.5, "width": 112, "height": 68},
  "north_deg": 90,                         // image-angle of the north arrow, clockwise from image-up: 0|90|180|270
  "rooms": [
    {"id":"R01","kind":"corridor","x0":0,"y0":30,"x1":112,"y1":36,
     "label":"Corridor C1","hazard":null}
  ],
  "doors": [
    {"id":"D01","a":"R01","b":"R02",
     "wall":{"orient":"h","line":30,"t0":10,"t1":12},
     "kind":"single","swing":"b_side","blocked":false,
     "exit_label":null,"step_free":true}
  ],
  "markers": [
    {"id":"M01","kind":"you_are_here","room_id":"R05","x":23.5,"y":50.5}
  ],
  "legend_items": ["open_door","blocked_door","exit","exit_steps","exit_ramp","fire","you_are_here","stairs","lift","scale_bar","north_arrow"],
  "render": {"style":"cad","resolution_long_side":1280,"degradation":0,"label_lang":"en"},
  "tier": 0, "audited": true
}
```

**Coordinates.** Origin at the footprint's top-left; `x` to the right, `y` downward; units are cells. Room bounds are half-open `[x0,x1) × [y0,y1)`. A door on wall `{"orient":"v","line":X,"t0":T0,"t1":T1}` lies on the vertical line `x = X` spanning `y ∈ [T0,T1]`; for `"h"`, on `y = line` spanning `x ∈ [T0,T1]`. **Door midpoint** = `(X, (T0+T1)/2)` or `((T0+T1)/2, Y)`. Door width in cells = `T1 − T0 ∈ {2,3}`.

**Exits are doors** with `b = "OUT"`, `exit_label ∈ {"A","B","C","D","E"}`, lying on the footprint perimeter. For exits, `step_free=false` means "Steps", `true` means "Ramp/level". Interior doors always have `step_free=true` in Tiers 0–1.

**Invariants (checked by `G01_schema`):**
1. Rooms tile the footprint exactly: union = `[0,W)×[0,H)`, no overlaps.
2. Each door's wall segment lies on the shared boundary of `a` and `b` (or on the perimeter for exits), with ≥1 cell margin from the segment ends.
3. Room labels unique; exit labels unique; labels from the controlled vocabulary (§6).
4. ≥1 exit; exactly one `you_are_here` marker, inside a non-hazard, non-lift, non-stair room, ≥2 cells from every wall.
5. `hazard` is non-null only for rooms of kind `room` or `lobby`, never for corridors, stairs, lifts, or the start-marker room.
6. Every non-corridor room has ≥1 door.

## 3. Knobs (`Knobs` pydantic model; defaults in `configs/knobs.default.yaml`)

| Knob | Type / range | Default | Tier | Notes |
|---|---|---|---|---|
| `n_rooms` | int 6–40 | 14 | 0 | Counts non-corridor rooms (incl. stair/lift) |
| `archetype` | `double_loaded`\|`cross`\|`ring` | sampled | 0 | See §4 |
| `n_exits` | int 1–5 | 3 | 0 | Labels A–E |
| `loop_density` | float 0–1 | 0.3 | 0 | Probability of extra doors that create cycles |
| `n_blocked` | int 0–4 | 1 | 0 | Blocked doors (interior or exit) |
| `n_hazards` | int 0–2 | 0 | 0 | Fire rooms |
| `n_stairs` | int 0–2 | 0 | 0 | Stair rooms |
| `lift` | bool | false | 0 | Lift room (never traversable) |
| `n_extinguishers` | int 0–8 | 0 | 1 | Markers for `sk09` |
| `north_deg` | {0,90,180,270} | 0 | 0 | Arbitrary angles are Tier 2 |
| `clutter` | int 0–3 | 1 | 0 | Furniture glyph density level |
| `label_density` | int 0–2 | 1 | 0 | 0 = key rooms only, 1 = all rooms, 2 = rooms + secondary text (areas) |
| `style` | `cad`\|`blueprint`\|`sketch`\|`poster` | `cad` | 0/1/2 | `blueprint`,`sketch` Tier 1; `poster` Tier 2 |
| `resolution_long_side` | {768,1024,1280,1600,2048} | 1280 | 0 | |
| `degradation` | {0,1,2,3} | 0 | 0/1/2 | 1–2 Tier 1 (audited); 3 Tier 2 |
| `label_lang` | `en`\|`hi`\|`ta` | `en` | 0/2 | `hi`,`ta` Tier 2 (unaudited) |
| `legend` | bool | true | 0 | Always true in audited builds |
| `scale_bar` | bool | true | 0 | Always true in audited builds |

Out-of-range ⇒ `invalid_knob` (HTTP 422 / CLI exit 2).

**Scene difficulty (scene-level part).** `scene_difficulty = 0.30·((n_rooms−6)/34) + 0.20·loop_density + 0.15·(clutter/3) + 0.10·(min(degradation,2)/2) + 0.10·(label_density/2)`. The item-level score adds `0.15·hops_norm`, where `hops_norm = min(1, (optimal_route_rooms − 2)/8)` and `optimal_route_rooms` counts rooms on the gold route (0 if not applicable). Bands: `easy < 0.33 ≤ medium < 0.66 ≤ hard`. Bands come **from knobs only**, never from model results.

## 4. Layout algorithm

**Footprint.** `area_cells ≈ n_rooms × U(90,160) + corridor_area`; aspect ratio `W:H ∈ [1.0, 2.2]`; clamp `W ≤ 200`, `H ≤ 140`, `min(W,H) ≥ 36`.

**Archetypes** (corridor rectangles first, then rooms fill the remaining rectangles by guillotine splits):

| Archetype | Corridors | Notes |
|---|---|---|
| `double_loaded` | 1 horizontal corridor, height 4–6, centred ±20% | Rooms above and below; vertical cuts |
| `cross` | 1 horizontal + 1 vertical corridor crossing (4 quadrants) | Good for loops and bottlenecks |
| `ring` | Inner block (core: stair/lift/plant rooms) wrapped by a rectangular ring corridor | Many cycles |

**Guillotine fill.** For each free rectangle: while it has area ≥ `2·MIN_ROOM_CELLS²` and room budget remains, split along its longer side at a random position keeping both parts ≥ `MIN_ROOM_CELLS` in each dimension; leaves become rooms. Distribute `n_rooms` across free rectangles proportionally to area; if a rectangle cannot produce its quota, the shortfall moves to others; fail and resample (max 20 tries) if the final count ≠ `n_rooms ± 1`.

**Adjacency.** Compute shared boundary segments between every pair of rectangles (integer arithmetic). A segment is door-eligible if its length ≥ `DOOR_WIDTH_CELLS_max + 2`.

**Door placement.**
1. Spanning connectivity: each non-corridor room gets one door to an adjacent corridor (or, if none adjacent, to its largest-boundary neighbour). Corridor–corridor junctions get `kind = "opening"` (width 3, never blocked).
2. Loops: for each remaining door-eligible segment between non-corridor rooms, add a door with probability `loop_density × 0.5`.
3. Door `kind`: `single` (width 2) 70%, `double` (width 3) 30%, `opening` only for corridor–corridor. `swing` ∈ {`a_side`,`b_side`,`none`}; `none` for `opening` and, when `label_density=0`, for all.

**Exits.** Choose `n_exits` perimeter segments adjacent to rooms or corridors, spread across at least `min(n_exits, 3)` distinct sides when possible. `step_free ~ Bernoulli(0.5)` with at least one `true` when a wheelchair skill is planned.

**Stairs and lift.** Pick `n_stairs` rooms of size ≥ 6×6 adjacent to a corridor and set `kind = "stair"`; pick one room for `lift` if requested. Stair rooms are traversable by `default` only. Lift rooms are traversable by nobody.

**Hazards.** Choose `n_hazards` rooms of kind `room` or `lobby` (never the start-marker room) → `hazard = "fire"`. Fire rooms are impassable for every persona.

**Blocked doors.** Choose `n_blocked` doors uniformly, excluding `opening` doors. The skill sampler may re-pick blocked doors to force an answer class or a decoy (§5 of `question-oracle-spec.md`).

**Markers.** `you_are_here` at a random cell centre `(i+0.5, j+0.5)` inside an eligible room; extinguishers at random cell centres in rooms/corridors, ≥3 cells apart.

**Failure handling.** Any invariant failure ⇒ resample that stage with the next sub-stream value (max 20). Persistent failure ⇒ scene rejected with reason `GEN_FAIL` (counted in the yield funnel).

## 5. Rendering spec (`render/`)

Pillow, drawn at **2× supersampling**, then downscaled with Lanczos to the target size.

**Canvas.** Plan bounding box + 3% margin; plus a bottom **legend strip** (height ≈ 12% of canvas, scales with image) holding the legend, scale bar and north arrow. `px_per_cell = floor(plan_area_px_long / max(W,H))`. Final image long side = `resolution_long_side`.

**Minimums (checked by `G07`):** at the 1024-px-long-side normalisation, wall stroke ≥ `MIN_WALL_PX` (2 px) and door gap ≥ `MIN_DOOR_GAP_PX` (8 px); label text height ≥ 12 px. The renderer computes `px_per_cell` and **refuses to render** (raises `RENDER_TOO_DENSE`) if these cannot be met at the chosen resolution; the sampler then retries with a larger `resolution_long_side` or fewer rooms.

**Style `cad` (Tier 0).** White background; walls black, thickness `max(MIN_WALL_PX·2, round(0.30·px_per_cell))` (in 2× space); room floors white; corridors very light grey (#F0F0F0); door gaps cut through walls; swing arcs thin grey (omitted when `swing=none`).

**Symbol vocabulary** (drawn by `render/symbols.py`; text per language in `configs/legend_vocab.yaml`):

| Legend id | Drawing | Text |
|---|---|---|
| `open_door` | Gap in wall + thin swing arc | "Door" |
| `blocked_door` | Gap filled with red bar and white ✕ glyph (two crossed strokes) | "Blocked (cannot be used)" |
| `exit` | Green block on the perimeter gap, circled letter, outward arrow | "Exit A" etc. |
| `exit_steps` | Three short stacked bars next to the exit | "Steps" |
| `exit_ramp` | Wedge/ramp triangle next to the exit | "Ramp" |
| `fire` | Red diagonal hatch over the room + flame glyph | "Fire (cannot be entered)" |
| `you_are_here` | Blue filled circle with crosshair | "You are here" |
| `stairs` | Parallel tread lines filling the room | "Stairs" |
| `lift` | Square with crossed diagonals | "Lift (not for use in fire)" |
| `extinguisher` | Red square, "FE" | "Fire extinguisher" |
| `assembly_point` | Green circle, "AP" | "Assembly point" |
| `scale_bar` | Bar with ticks at 0, 5, 10 m | "0 5 10 m" |
| `north_arrow` | Arrow glyph with "N", rotated by `north_deg` | |

The legend lists exactly the symbol ids that occur in the image (plus `scale_bar`, `north_arrow`); `legend_items` in `SceneSpec` and `render_meta.legend_items` must match (checked in `G04`).

**Labels.** Room label at the room centre (or at the largest empty area if clutter overlaps); text sizes scale with `px_per_cell` but never below 12 px (1024-normalised). Corridors get "Corridor C#". `label_density=0` hides labels for rooms that are not referenced by the question (the sampler passes the referenced set); referenced rooms are **always** labelled.

**Clutter.** Furniture glyphs (rectangles, circles, "desk" and "table" shapes, light grey) inside rooms with density by level (0 none; 1 ≈ 1 glyph per 60 cells²; 2 ≈ 1 per 35; 3 ≈ 1 per 20). Glyphs may not overlap door gaps, swing arcs, labels, markers or other glyphs (rejection sampling, 30 tries, else fewer glyphs).

**Style `blueprint` (T1):** white lines on blue (#1F4E9C); **`sketch` (T1):** walls with seeded sinusoidal jitter (amplitude ≤ 0.12·px_per_cell), slight line-width variation; geometry unchanged.

**Degradations (`render/degrade.py`; applied *after* clean render and *after* the gates that need clean pixels):**

| Level | Operations (all seeded) | Audited |
|---|---|---|
| 1 | Gaussian noise σ=3, JPEG round-trip quality 70, rotation ±2° with white fill | Yes (T1) |
| 2 | Level 1 + Gaussian blur σ=0.8 px, linear brightness gradient ≤ 12%, JPEG quality 55 | Yes (T1), only if `G05` still passes |
| 3 (`poster`) | Perspective warp, glare blob, stronger blur | **No** (T2, demo-only) |

Degraded items must pass `G05_ocr` on the **final** image; otherwise the sampler reduces the level or rejects.

**Ablation patch (`abl`, `abl_ctrl`).** A grey (#9A9A9A) rectangle with diagonal hatch and the text "Obscured" covering the bounding box of the target element plus `margin_cells=2`. The patch must cover **only** the target element (checked via the ID-buffer: elements ≥50% covered = `{target}`), and must not cover the legend, scale bar, north arrow, markers, or any label referenced by the question.

## 6. Label vocabulary (controlled; `configs/legend_vocab.yaml`)

`Room N`, `Office N`, `Store N`, `Kitchen`, `Toilet N`, `Plant Room`, `Lobby`, `Stairs`, `Lift`, `Corridor C#`. `N` is a unique integer 1–99 per prefix. English only in the audited dataset; `hi` and `ta` forms (e.g. Exit → "निकास", "வெளியேறு") are Tier 2 and **must be reviewed by a native speaker** before use.

## 7. `render_meta` (one JSON per rendered image)

```jsonc
{
  "scene_id":"…","variant":"orig","image_sha256":"…","width_px":1280,"height_px":812,
  "px_per_cell":9.0,"plan_origin_px":[24,24],
  "elements":[{"id":"D05","kind":"door","bbox_px":[x0,y0,x1,y1],"visible_frac":0.97}],
  "label_boxes":[{"element_id":"R05","text":"Room 7","bbox_px":[…]}],
  "clutter_boxes":[[…]],
  "legend_items":["open_door","exit","…"],
  "patch":{"element_id":"D05","bbox_px":[…]},
  "degradation":{"level":0,"params":{}},
  "style":"cad","render_version":"1.0"
}
```

`visible_frac` is computed by `verify/oracle2` (ID-buffer minus label/clutter/patch boxes) and written back by the gate, not by the renderer.

## 8. Edits (twins) — schema only; semantics in `question-oracle-spec.md` §7

```jsonc
{"type":"toggle_blocked","target_id":"D12","from":false,"to":true}
// types: toggle_blocked | set_step_free | move_hazard | add_hazard | rotate_north | add_marker | remove_marker | shuffle_clutter | restyle_labels | toggle_irrelevant_door
```

Edits change the `SceneSpec` minimally; the renderer re-renders deterministically. `shuffle_clutter` and `restyle_labels` change only cosmetic fields.

## 9. Determinism

- `scene_seed = int(sha256(f"{base_seed}:{index}").hexdigest()[:8], 16)`.
- Six sub-streams from `SeedSequence(scene_seed).spawn(6)`: `layout, doors, hazards, labels, questions, render`. A stage must only draw from its own stream and always draws the same number of values regardless of earlier rejections (use a fixed pool per attempt).
- All sets are sorted before iteration; JSON is written with `sort_keys=True, separators=(",",":")`.
- `render_version`, `generator_version` (git short hash) are stored in every record.
- `G12_determinism` re-renders 20 random items per build and compares SHA-256.

## 10. Gauge plugin (reuse proof, SQ9) — minimal spec

`families/gauge` implements the same `Plugin` protocol (see `api-spec.md` §4).

- **Scene:** a panel of 3–9 circular dials in a grid; each dial: `id`, `label`, `min`, `max`, `unit`, `value`, `red_zone: [lo, hi]`, tick spacing. Needle angle = linear map of value over a 270° sweep.
- **Skills (6):** read value (tolerance ±2% of span), which dial is closest to its red zone, is dial N in the red zone (yes/no), compare two dials, nonexistent dial ("gauge 11") ⇒ `ANS_CBD`, count dials in red zone.
- **Oracle 1:** arithmetic on the spec. **Oracle 2:** needle-angle extraction with classical CV (Hough/line fitting) if time permits; otherwise `oracle2_status: "not_implemented"`.
- **Passes:** conformance suite (schema, determinism, oracle present, gates G01/G04/G05/G09/G12); no persona, no variants other than `orig` and `flip`.

## 11. Assumptions

- A single floor; level changes are represented only by `stair` rooms and exit `step_free`.
- Straight-line walking inside convex rooms is an acceptable approximation (stated in `LIMITATIONS.md`).
- Door widths are cosmetic in Tiers 0–1 (no persona rule depends on width).
