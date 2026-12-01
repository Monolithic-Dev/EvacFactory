# Phase 10: Reuse Proof — Gauge Plugin (optional, cut-first)

## Header

- **Goal (done means):** A second image family, `gauge` (dial panels), runs through the **same** core, gates, harness and analysis via the `Plugin` interface, passes the conformance suite, and appears on the Validity Card as `second_family`. This proves the engine is reusable (spec `prd.md` FR-21). It is **not** a second flagship: it must never delay Phases 7–9.
- **Squad:** **SQ9** (all code). SQ8 reviews the conformance wiring; SQ4 advises on Oracle 2 only if time permits.
- **Window:** Mon 30 Nov (after Tier 0 freeze) – Wed 2 Dec. **Share:** 4%.
- **Preconditions:** Phase 6 done (`tier0-freeze`; `core/plugin.py::Plugin` frozen; `REGISTRY` and `get_plugin` exist); Phase 1 constants/enums. `families/_template/` exists as an empty skeleton from Phase 1.
- **Specs implemented:** `generator-spec.md` §10 (gauge plugin), `api-spec.md` §4 (`Plugin` protocol, conformance), `prd.md` FR-21, `validation-gates.md` §7 (`second_family`), `testing.md` §1 (conformance layer), `roadmap.md` §2 (SQ9) and §5 (rank 5).

## Task breakdown

1. **`families/_template/`** (do first; Mon morning): `README.md` ("how to add a family in 6 steps"), stubs `knobs.py`, `scene.py`, `render.py`, `questions.py`, `oracle.py`, `__init__.py` with a commented `REGISTRY["<family>"] = <Plugin>` line. This is the copy-me artefact judges can read.
2. **Schemas:** extend `core/schemas.py` **additively** (no `schema_version` bump; approved by SQ8 lead under the freeze-exception process because `core/` is frozen): `GaugeScene(SceneSpecBase)` with `dials: list[Dial]`, `Dial(id, label, min, max, unit, value, red_lo, red_hi, tick)`; `SceneSpecBase` is a thin common base (`scene_id, family, seed, base_seed, index, knobs, render, tier, audited, variant, parent_scene_id, edit`). **If this requires changing the frozen `SceneSpec`, instead place `GaugeScene` in `families/gauge/schemas.py` and store it in `scenes.jsonl` with `family:"gauge"`** (preferred; no core change).
3. **`families/gauge/knobs.py`:** `GaugeKnobs(Knobs)` fields: `n_dials` (3–9), `clutter` (0–2), `resolution_long_side`, `style` (`cad` only), `red_zone_prob` (0.3–0.7); `sample_knobs(rng, band)`.
4. **`families/gauge/scene.py`:** `sample_scene(base_seed, index, knobs) -> GaugeScene` using `make_streams`; grid layout of dials; each dial: unit and range from a small vocabulary (`bar 0–10`, `°C 0–120`, `rpm 0–6000`, `V 0–250`); `value` uniform in range with a minimum 3% distance from the red-zone boundary (ambiguity guard); red zone as `[lo, hi]` of 10–25% of the span.
5. **`families/gauge/render.py`:** `render(scene, out_dir) -> RenderResult` (Pillow, 2× supersampling): dial face, 270° sweep, ticks with numeric labels (≥12 px at 1024 normalisation), red arc, needle, dial label; legend not required; produces `render_meta` with `elements` = dial boxes and needle boxes, `label_boxes`.
6. **`families/gauge/questions.py`:** six skills registered with ids `gk01_read_value` (number, tolerance ±2% of span), `gk02_closest_to_red` (choice among dial labels), `gk03_in_red_zone` (yes_no), `gk04_compare` (choice: which of two dials reads higher after normalising to % of span), `gk05_nonexistent` (choice/yes_no, `ANS_CBD` when the asked dial label does not exist), `gk06_count_red` (number, exact). `GaugeSkill` implements the `Skill` protocol; `answer_type` values reuse the enums; **skill ids are additive enum members stored as plain strings in `Item.skill_id` for this family** (the `SkillId` enum accepts `Literal` strings with a `gk` prefix when `family=="gauge"`; validator added in `families/gauge/schemas.py`).
7. **`families/gauge/oracle.py`:** `oracle1(scene, question) -> Gold` computing from the spec: normalised position `(value-min)/(max-min)`, distance to red zone, etc.
8. **Oracle 2 (only if time permits, Tue):** `verify/oracle2/gauge.py` estimates the needle angle from a gauge-specific ID-buffer (needle pixels class), using the principal axis of needle pixels (numpy SVD) and the dial centre; maps angle → value; compares with `compare_answers` using ±2% span. If not done by **Tue 18:00**, set `oracle2_status="not_implemented"` for the family (card shows it).
9. **`families/gauge/__init__.py`:** `class GaugePlugin(Plugin)` implementing all methods (`knobs_model`, `sample_scene`, `render`, `skills`, `edits` (supports `toggle_value` for `flip` and `shuffle_clutter` for `dist` only), `oracle1`, `oracle2_factory` (returns the Oracle 2 above or `None`), `conformance_fixtures` (5 JSON scenes in `tests/golden/gauge/`)); register `REGISTRY["gauge"]`.
10. **Pipeline integration:** `pipeline.build(family="gauge", ...)` already dispatches via `get_plugin(family)`; add `--family gauge` handling in `cli.py`; gates that apply: `G01`(family-specific schema via plugin), `G04` (visibility of dial/needle), `G05` (OCR of dial numbers/labels), `G09`, `G12`; gates `G02/G03/G06/G07/G08/G10/G11` run only where the plugin declares support (`Plugin.supported_gates()` — **additive optional method with default "all"**; if undesirable, the registry skips gates that raise `NotApplicable`).
11. **Conformance suite (`tests/conformance/test_plugin_conformance.py`)**, parametrised over `["evac","gauge"]` via `REGISTRY`: `test_schema_roundtrip`, `test_sample_scene_deterministic`, `test_render_hash_stable`, `test_oracle1_present_for_each_skill`, `test_gates_run_without_exception`, `test_build_small_produces_valid_items` (`build --family <f> --n 5`), `test_golden_fixtures_match_oracle1`.
12. **Build and card:** `make generate SEED=8 N=60` with `--family gauge` into `data/builds/b0008-g0`; run `verify`; evaluate **one** model on 120 items (`--run-id r006`) to show the pipeline end to end; add `second_family` block to the card (`family`, `conformance: true`, `n_items`, `oracle2_status`, accuracy with CI for the one model) via `analysis/card.py` (SQ6 consumes the block).
13. **Docs:** `families/gauge/README.md` (what it covers, what it doesn't, limitations) and a short "second family" section for the root `README.md` (SQ8).

## Real-world engineering concerns

- **Isolation:** gauge code lives only under `families/gauge/` and `verify/oracle2/gauge.py`; it must not alter Tier-0 or Tier-1 evac behaviour (CI runs `tests/e2e/test_tier0_unchanged.py` on every gauge PR).
- **Determinism and validity:** same standards as evac for seeding, hashing, legibility; numbers on dials must pass `G05`; values keep a margin from red-zone edges to avoid ambiguous items.
- **Scope honesty:** the family is deliberately thin (6 skills, no personas, variants `orig` and `flip`/`dist` only); the card says so.
- **No cross-contamination of statistics:** gauge results are reported separately and never mixed into evac headline metrics.

## Definition of done

- [ ] `tests/conformance` passes for both `evac` and `gauge` in CI.
- [ ] `uv run evacfactory build --family gauge --seed 8 --n 60 --tier 0 --out data/builds/b0008-g0` followed by `verify --strict` exits 0 (with the gates listed in step 10).
- [ ] One model evaluated on ≥120 gauge items; accuracy with Wilson CI appears in `validity_card.json.second_family`.
- [ ] `families/_template/README.md` lists the six steps and a reviewer can follow it to stub a new family in <30 minutes (checked by one SQ8 member who did not write it).
- [ ] `oracle2_status` is `"implemented"` with agreement ≥90% on 300 items, or `"not_implemented"` and stated on the card.
- [ ] Evac Tier-0 manifest hash unchanged; CI green; tag `phase-10-done` (Wed 2 Dec).

## Risks and blockers

| Risk | Mitigation |
|---|---|
| Needle/number rendering legibility problems | Large dials, ≥12 px labels at 1024 normalisation, G05 gate; reduce `n_dials` |
| Scope creep into a second flagship | Hard stop Wed 2 Dec 12:00; Oracle 2 first to be cut; six skills max |
| Core schema pressure | Keep `GaugeScene` inside `families/gauge/`; no changes to frozen `SceneSpec` |
| Gate interface mismatch (`NotApplicable`) | Registry change reviewed by SQ4; tested by conformance suite |

## Time budget

4% of build effort (one squad, Mon–Wed). **Cut first:** Oracle 2 for gauge, the one-model evaluation (replace by mock run), `gk04`/`gk06`. **Cut next:** the entire family; keep `families/_template/` and the README note ("second family planned") so the reuse claim stays honest. **Never cut:** the conformance suite for `evac` (it is useful on its own).

## Handoff

Phase 9 and 11 can reference `second_family` on the card and the template README in the submission. If cut, they must state "reuse demonstrated by the `Plugin` interface and template only". **Tag:** `phase-10-done` (Wed 2 Dec) or `phase-10-cut` with a note in `docs/known-issues.md`.

## Assumptions

- Gauge skill ids use a `gk` prefix and live outside the evac `SkillId` enum to avoid touching frozen code; `Item.skill_id` is a string validated per family.
- `Plugin.supported_gates()` is an optional additive method; the default implementation returns all gates.
- Dial vocabulary (units/ranges) is invented for this plan; it is documented in the family README as synthetic.
