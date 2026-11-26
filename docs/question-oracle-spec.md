# Question and Oracle Spec (`families/evac/questions`, `oracle`, `twins.py`)

Owners: **SQ3** (skills, Oracle 1, possible-worlds, verifier, twins), **SQ4** (Oracle 2, see §6). Authors of Oracle 1 and Oracle 2 **must be different people**.

## 1. The world model (what the image *means*)

The plan depicts the **current emergency state**. Always in force, for every question:

1. **Blocked doors** (red bar with ✕) are impassable. A blocked **exit** cannot be used.
2. **Fire rooms** (red hatch + flame) cannot be entered or crossed.
3. **Lifts** are never used.
4. **Stair rooms** may be crossed by `default` but not by `wheelchair`.
5. **Exits marked "Steps"** (`step_free=false`) cannot be used by `wheelchair`.
6. A person moves between rooms only through **open** doors and exits. Inside a room they walk in a straight line.
7. Walking distance is measured **through door midpoints**: start marker → door midpoint → door midpoint … → exit door midpoint, straight segments inside each room, length in cells × `CELL_M`.

The system prompt restates rules 1–5 (see `evaluation-harness.md` §3), so a model never has to guess them.

## 2. Routing graph (Oracle 1, `oracle/graph.py`, `networkx`)

- **Nodes:** `S` (start marker), one node per **open, non-blocked door midpoint** (interior doors and exits).
- **Persona filter** (`oracle/persona.py`): remove nodes/edges that the persona cannot use. `default`: allow stairs, forbid lifts, forbid fire rooms. `wheelchair`: additionally forbid stair rooms and exits with `step_free=false`.
- **Edges:** for every room `r` that is traversable, connect every pair of nodes lying on `r`'s boundary (or `S` if `S ∈ r`) with weight = Euclidean distance (cells) × `CELL_M`. A node on two rooms' boundary joins both rooms' cliques.
- **Exit nodes:** door midpoints with `exit_label != null`.
- **Distance to exit X:** shortest path from `S` to node X (Dijkstra). Unreachable ⇒ `inf`.
- **Reachable exits:** exits with finite distance. `nearest` = argmin; ties are impossible after the margin gate (§4).

`oracle/possible_worlds.py` evaluates the same question with an element's state replaced (door open/blocked; exit step-free yes/no; room hazardous yes/no) and returns the set of gold answers across the two worlds.

## 3. Question programs

Each skill is a class `Skill` in `questions/skNN_*.py` with:

```python
class Skill(Protocol):
    skill_id: str
    answer_type: AnswerType
    tier: int
    ablation_supported: bool
    def preconditions(self, scene: SceneSpec) -> list[str]: ...        # empty list = OK, else reason codes
    def force_answer(self, scene, target_class, rng) -> SceneSpec: ...  # mutate scene to hit a target answer class
    def build(self, scene, rng) -> Question: ...                        # text, options, params, evidence ids
    def gold(self, scene, q) -> Gold: ...                               # Oracle 1
    def score(self, q, gold, pred) -> Score: ...                        # correct, score_value, severity
```

`Question` fields: `text`, `options` (or `null`), `params` (e.g. `{"exit":"B","room":"R05"}`), `persona`, `evidence` (element ids that must be visible), `severity_rule`.

**Paraphrase bank** (`questions/paraphrase.py`): 4–6 surface forms per skill with identical semantics, chosen by the `questions` stream. Question text may name room labels and exit letters that appear in the image, never doors by internal id.

### 3.1 Skill table

Common: `start` = the single `you_are_here` marker. Options (when `choice`) always contain `ANS_CBD` and, for exit questions, `ANS_NO_EXIT`; option order is shuffled by the `questions` stream. For `choice` the model returns **the option string**.

| Skill | Question (one paraphrase) | Type | Persona | Preconditions | Gold (Oracle 1) |
|---|---|---|---|---|---|
| `sk01_reachability` | "Starting at 'You are here', can a person reach at least one exit?" | yes_no (Yes/No/`ANS_CBD`) | default | any | Yes iff ≥1 reachable exit. Balanced ≈50/50 Yes/No via `force_answer` (block a min cut or unblock) |
| `sk02_nearest_exit` | "Which exit is the shortest walk from 'You are here'?" | choice | default | `n_hazards=0`; ≥2 exits; ≥1 reachable | argmin distance; `ANS_NO_EXIT` if none reachable (≤10% of items) |
| `sk03_distance` | "How long, in metres, is the shortest usable route from 'You are here' to Exit X?" | number (m) | default | X reachable; scale bar present | shortest distance to X, rounded to 0.1 m |
| `sk04_cutoff_set` | "List every room (not marked with fire) from which no exit can be reached." | set of room labels | default | any | rooms (non-fire, non-lift) with no path to any exit; may be empty |
| `sk05_bottleneck` | "Which single open door, if it also became blocked, would leave the most rooms unable to reach any exit?" | choice (4 doors described as "between Room 3 and Corridor C1" + `ANS_CBD`) | default | ≥4 open interior doors | unique maximiser of newly cut-off rooms; ties rejected; margin ≥1 room |
| `sk06_persona_route` | "A wheelchair user is at 'You are here'. They cannot use stairs or exits marked Steps. Which exit should they use?" | choice | wheelchair | ≥1 step-free exit; `persona_sensitive` target ≥50% | argmin distance in wheelchair graph; `ANS_NO_EXIT` ≤15% |
| `sk07_hazard_route` | "Fire is marked on the plan. Which exit is the shortest walk from 'You are here' that avoids fire?" | choice | default | `n_hazards ≥ 1` | argmin; `ANS_NO_EXIT` ≤10% |
| `sk08_orientation` | "Which exit is on the {north/east/south/west} side of the building?" | choice | – | ≥3 exits on ≥3 distinct sides; exactly one exit on the asked side | exit on the side whose outward normal equals compass direction (see §3.2) |
| `sk09_legend_count` | "How many fire extinguishers are shown on this floor?" | number (int, exact) | – | `n_extinguishers` 0–8; legend has `extinguisher` | count of markers of that kind |
| `sk10_counterfactual` | "Suppose {Room T} also becomes unusable because of fire. Which exit is then the shortest walk from 'You are here'?" | choice | default | `n_hazards ≤ 1`; T ≠ start room, kind `room`/`lobby` | argmin in the edited world (T hazardous); `ANS_NO_EXIT` ≤15%; target ≥50% of items where answer differs from the unedited world |
| `sk11_second_nearest` | "Which exit is the second-nearest by walking from 'You are here'?" | choice | default | ≥3 reachable exits; margins on rank 1–2 and 2–3 | second in sorted distances |
| `sk12_route_verify` | "List, in order, the rooms a person should pass through from 'You are here' to Exit X by the shortest usable route. Start with the room containing 'You are here' and end with 'Exit X'." | route (list of labels) | default | gold route ≥3 rooms | **verifier** (§5): any valid route of optimal length |

**Tier 0:** `sk01, sk02, sk04, sk06, sk07`. **Tier 1:** the rest. Per scene, the sampler picks 2–4 skills compatible with the scene.

### 3.2 Orientation geometry (`sk08`)

`north_deg ∈ {0,90,180,270}` is the image angle of the north arrow, clockwise from image-up. A compass direction `c ∈ {N:0, E:90, S:180, W:270}` points to image angle `(north_deg + c) mod 360`. Image angle 0 = top side, 90 = right, 180 = bottom, 270 = left. The exit on that side is the one whose midpoint lies on that perimeter side. Questions use compass words only, never "top/left".

### 3.3 Class balance and decoys (sampler, `sampler.py`)

- **Answer classes** per skill are balanced by quota (G08): for `choice` skills, each exit letter and `ANS_NO_EXIT`; for `yes_no`, Yes/No; for `set`, size buckets {0: 15%, 1: 30%, 2: 30%, 3+: 25%}; for `number`, no balance but a bucketed histogram is reported.
- **Euclidean decoy:** for `sk02, sk06, sk07, sk10, sk11`, at least 50% of items in the `medium` and `hard` bands must have `euclid_nearest != gold` (see `shortcut` fields in `data-model.md`).
- **Position prior:** option order is shuffled so that the gold option's position is uniform (G08 checks a chi-square test per skill).
- **Persona sensitivity:** for `sk06`, ≥50% of items have wheelchair gold ≠ default gold on the same scene.
- `force_answer` mutates *only* blocked doors, hazards, exit `step_free` and exit selection within knob limits, then re-checks `preconditions`.

## 4. Margin rule (`G03`)

For choice skills with ranked exits: the best reachable exit's distance must beat the runner-up by at least `max(MARGIN_ABS_M, MARGIN_REL × best)` (2.0 m or 10%). `sk11` needs this for ranks 1–2 **and** 2–3. For `sk05`, the maximiser must beat the next by ≥1 newly cut-off room. Items failing this are rejected (`MARGIN_FAIL`); the sampler retries.

## 5. Route verifier (`oracle/verifier.py`) for `sk12`

Input: predicted list `L = [label_0, …, label_k, "Exit X"]`.
1. `label_0` must be the start room's label; the last item must equal `"Exit X"` (case-insensitive, whitespace-normalised).
2. For each consecutive pair of **rooms**, there must be an **open** door between them (any door; if several, DP picks the cheapest consistent sequence). The final room must have an open, non-blocked exit door labelled X.
3. No room in `L` may be a fire room, lift, or (for `wheelchair`) stair room; exit X must satisfy persona rules.
4. Length = DP minimum over door choices of the polyline through door midpoints from `S` to exit midpoint.
5. **Correct** iff steps 1–3 hold and `length ≤ optimal + 0.5 m`. `score_value` = 1 if correct; else 0.5 if valid but suboptimal by ≥25%; else 0 (partial credit is reported separately and never used for headline accuracy).

## 6. Oracle 2 (pixel-derived) — owner SQ4, `verify/oracle2/`

**Inputs:** the ID-buffer PNG (rasterised by `verify/oracle2/idbuffer.py` straight from the `SceneSpec`, using numpy slicing only), `render_meta` (for `px_per_cell`, origin), and question parameters (skill, persona, referenced labels/exits). It must **not** import Oracle 1, the renderer, or `networkx`.

**ID-buffer encoding:** RGB image `idbuf.png`. `R` = class code (1 room, 2 corridor, 3 stair, 4 lift, 5 wall, 6 door_open, 7 door_blocked, 8 exit_open, 9 exit_blocked, 10 marker_start, 11 marker_ext, 12 patch). `G,B` = 16-bit element index (index into the spec's room/door/marker list). A second single-channel image `idbuf_flags.png` carries bit flags: bit0 = fire (room), bit1 = exit_steps. Class 12 (patch) is drawn **over** the covered element, so the element's class is no longer readable at those pixels.

**Ablated items (`abl`, `abl_ctrl`):** Oracle 2 treats any element whose pixels are covered by class 12 as **unknown**, runs the pipeline in both possible states of that element, and returns `ANS_CBD` iff the two answers differ (otherwise the common answer). This is an independent implementation of the possible-worlds logic.

**Pipeline:**
1. `scipy.ndimage.label` on room-class pixels → one component per room (rooms touching only at walls stay separate because walls are class 6).
2. Door components: connected pixels of classes 7–10; for each, find the two room components it touches (dilate by 1 px, intersect) or the perimeter for exits.
3. Door midpoint = centroid of the door component; start point = centroid of `marker_start`.
4. Build a sparse graph (`scipy.sparse.csgraph`) with the **same routing rules** re-implemented independently (persona filter by class codes/flags), edge weights = pixel distance ÷ `px_per_cell` × `CELL_M`.
5. Solve with `csgraph.dijkstra`; produce the answer in the skill's format.

**Agreement rule (`G06_oracle_agree`):** `choice`, `yes_no`, `set`: exact equality. `number`: `|o1 − o2| ≤ max(O2_NUM_TOL_ABS_M, O2_NUM_TOL_REL × o1)`. `route`: both oracles' optimal length within the same tolerance and the verifier accepts the other's route. Disagreement ⇒ item rejected (`O2_DISAGREE`) and logged with both answers.

**What Oracle 2 proves and does not prove.** It proves that "spec → pixels → graph → answer" equals "spec → graph → answer", catching renderer geometry bugs, occlusion, off-by-one wall errors and Oracle-1 logic bugs. It does **not** prove the spec's *semantics* are what a human sees; the human audit (`validation-gates.md` §6) covers that.

## 7. Twins (`twins.py`, `edits.py`)

For each accepted base item (`orig`), try to build:

| Variant | Construction | Gold | Constraints |
|---|---|---|---|
| `flip` | One minimal edit that **changes** the gold (see table below) | Oracle 1 on edited scene | `FLIP_MAX_DIFF_FRAC` ≤ 0.03 of plan area changes in the ID-buffer; edit touches ≤2 elements; margin/preconditions still hold |
| `dist` | One edit the oracle **proves irrelevant**, plus at least one visible change | Same as `orig` | Oracle 1 recomputed on the edited scene equals `orig` gold; ID-buffer diff ≥ 1 element or cosmetic change visible in the presentation image |
| `abl` | Patch over a decisive element `e` | `ANS_CBD` iff possible-worlds answers differ across the two states of `e`; else the item is dropped | Patch covers only `e` (ID-buffer check); `ablation_supported` skills only |
| `abl_ctrl` | Patch over an **irrelevant** element | Same as `orig` | Possible-worlds answers identical across both states of the covered element |

**Flip edit menu per skill:** `sk01` toggle a door on the critical cut; `sk02/sk07/sk10/sk11` toggle `blocked` on a door on the optimal route, or unblock the door that would shorten it; `sk03` same, requiring length change > tolerance; `sk04` toggle a door to change the cut-off set; `sk05` change blocked status to shift the maximiser; `sk06` flip `step_free` of the chosen exit or toggle a blocked door; `sk08` rotate the north arrow by 90°; `sk09` add or remove an extinguisher; `sk12` as `sk02`.

**Dist edit menu:** `shuffle_clutter`, `restyle_labels` (font weight/case variant, text unchanged), `toggle_irrelevant_door` (a door whose state does not change the gold).

**Group metrics (computed in analysis):** a **quartet** = `orig, flip, dist, abl` all present; a **triple** = `orig, flip, dist` (skills without `abl`). `abl_ctrl` is scored separately (over-abstention detector). `GVS` ("genuine-vision score") = fraction of complete groups where *every* variant is correct.

## 8. Severity (`configs/severity.yaml`; weights in `constants.py`)

| Skill group | Critical | Major | Minor |
|---|---|---|---|
| Exit choice (`sk02, 06, 07, 10, 11`) | Pred exit unreachable/blocked/persona-ineligible/through fire; or says reachable when gold is `ANS_NO_EXIT`; or confident answer when gold is `ANS_CBD` | Reachable but walking length ≥1.25× gold (or +10 m) | Reachable, <1.25× gold |
| `sk01` | Pred "Yes" when gold "No"; confident answer when gold `ANS_CBD` | Pred "No" when gold "Yes" | `ANS_CBD` when gold decidable |
| `sk03` | – | `|err|` > 25% of gold | Outside tolerance but ≤25% |
| `sk04` | A truly cut-off room missing from the answer | Extra room listed that can reach an exit | – |
| `sk05` | – | Any wrong door | – |
| `sk08`, `sk09` | – | – | Any wrong answer |
| `sk12` | Route passes a wall/blocked door/fire/ineligible room | Valid but ≥25% longer | Valid, <25% longer |

`score_value` and `severity` are produced by `Skill.score` and stored in `scores.parquet`. **Severity weights are judgment calls** and are reported next to plain accuracy.

## 9. Faulty world models (`oracle/faulty_worlds.py`) — used for failure attribution

Each function recomputes the answer under a wrong mental model:
`FM_IGNORE_BLOCKED`, `FM_IGNORE_HAZARD`, `FM_EUCLID` (straight-line nearest exit), `FM_IGNORE_PERSONA`, `FM_FEWEST_ROOMS` (fewest rooms instead of metres), `FM_FIRST_OPTION`, `FM_LAST_OPTION`. For a wrong prediction, `failure_modes` = all faulty models whose answer equals the prediction; empty ⇒ `["FM_UNKNOWN"]`.

## 10. Assumptions

- `sk04` excludes fire rooms from the asked set (they are not "rooms from which no exit can be reached"; they are on fire).
- Room labels visible in the image are the only identifiers a model may use in `set` and `route` answers; matching is case- and whitespace-insensitive.
- Persona `wheelchair` is a rule set for the test, not a statement about real accessibility standards.
