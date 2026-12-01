# Phase 7: Tier 1 (Twins, Remaining Skills, Styles, Extra Gates)

## Header

- **Goal (done means):** Every supported group has its `flip`, `dist`, `abl`, `abl_ctrl` variants; skills `sk03, sk05, sk08, sk09, sk10, sk11, sk12` work end to end with Oracle 1 **and** Oracle 2; gates `G10` and `G11` and baselines `B01, B02, B05, B06, B07` run; `ring` archetype, `blueprint`/`sketch` styles and degradation levels 1–2 render; the **generator code freeze** (tag `audit-freeze`) is pushed **Tue 1 Dec evening** and the final build starts overnight.
- **Squads:** **SQ1** (ring, extinguishers, scene edits), **SQ2** (styles, degradation, patch drawing), **SQ3** (skills, twins, possible worlds, verifier, faulty worlds), **SQ4** (Oracle 2 extensions, G10/G11, learned baselines), **SQ5** (B01/B02 runners), **SQ6** (shortcut audit), **SQ10** (red team review of twins).
- **Window:** Mon 30 Nov – Tue 1 Dec. **Share:** 12%.
- **Preconditions:** Phase 6 done (`tier0-freeze`, `build`/`verify` working, schemas v1.0). Tier-0 frozen files may be edited **only** via the freeze-exception process; this phase adds new files and extends registries without changing Tier-0 behaviour (Tier-0 golden tests and a Tier-0 build hash check must still pass: `tests/e2e/test_tier0_unchanged.py`).
- **Specs implemented:** `question-oracle-spec.md` §3 (Tier-1 skill rows), §5 (route verifier), §6 (Oracle 2 for `abl` and Tier-1 skills), §7 (twins), §9 (faulty worlds); `generator-spec.md` §3–§5 (ring, styles, degradations, patch), §8 (edits); `validation-gates.md` §2 (`G10`, `G11`), §3 (`B01`, `B02`, `B05–B07`), §4; `data-model.md` §3 (`twins`, `variants_missing`); `testing.md` §2 T-RND-04, T-O1-04, T-O1-05, §3 P8, §4 M1–M7; `edge-cases.md` EC-12, EC-13, EC-26, EC-27, EC-28, EC-39.

## Task breakdown

### A. Scene and renderer extensions (SQ1, SQ2)
1. **`archetypes.ring(W,H,rng)`** → `(corridors, free_rects)`: inner core rectangle (stairs/lift/plant rooms placed there by `assign_special_rooms`) wrapped by a ring corridor (4 rectangles); register `ARCHETYPES["ring"]`.
2. **`markers.place_extinguishers`** wired when `n_extinguishers>0`; `render/symbols.draw_extinguisher` used; `compute_legend_items` includes `extinguisher`.
3. **`render/blueprint.py::render_blueprint(scene, out_dir)`** and **`render/sketch.py::render_sketch(scene, out_dir)`**: share geometry and symbol code with `cad.py` via a `StyleParams` object (palette, jitter amplitude ≤0.12·`px_per_cell`, seeded from `streams.render`); `render/__init__.py::render(scene, out_dir)` dispatches on `scene.render.style` (`poster` raises `NotImplementedError` in the audited path).
4. **`render/degrade.py::apply_degradation(img, level, rng)`**: level 1 = Gaussian noise σ=3, JPEG round-trip q=70, rotation ±2° with white fill; level 2 = level 1 + Gaussian blur σ=0.8 px, brightness gradient ≤12%, JPEG q=55 (exactly `generator-spec.md` §5); record `degradation={"level":n,"params":{…}}` in `render_meta`; the clean render is kept for gates that need it (`G04`, ID-buffer geometry) and **`G05` runs on the degraded final image** (EC-13); if `G05` fails, `pipeline.process_scene` retries once with level−1 then rejects.
5. **Ablation patch:** `render/patch.py::draw_patch(img, bbox_px, margin_px)` draws the grey (#9A9A9A) hatched rectangle with the text "Obscured"; `SceneSpec.patch` (`element_id`, `margin_cells=2`) is honoured by every style; `visible_frac` accounts for the patch (Phase 4 G04).

### B. Tier-1 skills and oracles (SQ3)
6. **Skills** (`families/evac/questions/`; each with `preconditions/force_answer/build/gold/score` as in Phase 3):
   - **`sk03_distance.py`** (`number`, metres): gold = `exit_distances(...)[X]` rounded to 0.1 m for a reachable exit X chosen uniformly; scoring `|a−g| ≤ max(NUM_TOL_ABS_M, NUM_TOL_REL*g)`; severity `distance`; `params={"exit":"B"}`; requires scale bar.
   - **`sk05_bottleneck.py`** (`choice`): candidate doors = open interior doors; for each compute `newly_cut_off = |rooms_cut_off(blocked+door) − rooms_cut_off(base)|`; gold = unique maximiser (ties rejected; margin ≥1 room); options = 4 door descriptions `"the door between Room 3 and Corridor C1"` + `ANS_CBD`; severity `bottleneck`; **margin extension in G03**: `Gate` reads `answer_aux["newly_cut_off"]` (list) for this skill.
   - **`sk08_orientation.py`** (`choice`): per `question-oracle-spec.md` §3.2; precondition ≥3 exits on ≥3 sides and exactly one exit on the asked side; options `Exit A…`, `ANS_CBD`; severity `minor_only`.
   - **`sk09_legend_count.py`** (`number`, exact int): counts `extinguisher` markers (0–8); requires legend symbol; severity `minor_only`.
   - **`sk10_counterfactual.py`** (`choice`): picks room T (not start, kind `room`/`lobby`, on the current optimal route in ≥50% of items); `Overrides(add_hazard={T})`; gold = argmin in the edited world, `ANS_NO_EXIT` ≤15%; quota: ≥50% items where gold differs from the unedited gold (store `answer_aux["unedited_gold"]`); `ablation_supported=True`.
   - **`sk11_second_nearest.py`** (`choice`): ≥3 reachable exits; margins on rank 1–2 and 2–3 (G03 extension via `answer_aux["ranked_distances"]`).
   - **`sk12_route_verify.py`** (`route`): gold route from `route_rooms(...)`; `score()` calls `verify_route` (below); `answer_aux["route_gold"]`, `["optimal_length_m"]`; text per spec; severity `route`.
7. **`oracle/verifier.py::verify_route(scene, persona, exit_label, route_labels, overrides=None) -> RouteVerdict(valid: bool, optimal: bool, length_m: float, reason: str | None)`** implementing steps 1–5 of `question-oracle-spec.md` §5: label→room map, consecutive-room open-door check, persona/hazard/lift rules, DP over door choices for minimal polyline length, optimality tolerance `0.5 m`; reasons `bad_start`, `no_door`, `blocked_door`, `fire_room`, `lift`, `persona`, `exit_mismatch`, `suboptimal`.
8. **`oracle/possible_worlds.py`** (implement the Phase 3 stub): `worlds_for(scene, element_id)`; `answers_across_states(skill, scene, question, element_id) -> set[Answer]`; `decisive_elements(skill, scene, question) -> list[str]` (elements whose two states yield different gold); `irrelevant_elements(...)`.
9. **`oracle/faulty_worlds.py`**: functions `fm_ignore_blocked`, `fm_ignore_hazard`, `fm_euclid`, `fm_ignore_persona`, `fm_fewest_rooms`, `fm_first_option`, `fm_last_option` and `attribute(item, scene, pred) -> list[str]` (labels per `question-oracle-spec.md` §9; empty ⇒ `["FM_UNKNOWN"]`); wire into Phase 5 `scoring.score_response`.
10. **`twins.py`** and **`edits.py`**
    - `edits.apply_edit(scene, edit: Edit) -> SceneSpec` supporting `toggle_blocked`, `set_step_free`, `move_hazard`, `add_hazard`, `rotate_north`, `add_marker`, `remove_marker`, `shuffle_clutter`, `restyle_labels`, `toggle_irrelevant_door`; returns a new `SceneSpec` with `parent_scene_id`, `variant`, `edit`, scene id `f"{parent}-q{qidx:02d}-{variant}"`.
    - `twins.make_flip(scene, item, skill, rng) -> TwinResult | None` picks an edit from the skill's **flip menu** (`question-oracle-spec.md` §7), applies it, re-asks Oracle 1; accept iff gold changed and preconditions/margin hold; `make_dist(...)` picks `shuffle_clutter`/`restyle_labels`/`toggle_irrelevant_door` and accepts iff gold unchanged **and** ≥1 visible change; `make_abl(...)` picks a decisive element, sets `scene.patch`, gold `ANS_CBD` via possible worlds; `make_abl_ctrl(...)` picks an irrelevant element, gold = `orig` gold; skills without `ablation_supported` return `None` for `abl`/`abl_ctrl` and `variants_missing` records them.
    - `twins.build_twins(scene, item, skill, rng) -> dict[Variant, Item]`: fills `item.twins`, builds twin `Item`s with `group_id` shared and `item_id` suffixes `-flip`, `-dist`, `-abl`, `-abl_ctrl`.
    - Wire into `pipeline.process_scene` **after step 3 (render of `orig`)**: render each twin scene; run `run_item_gates` for each twin; a twin that fails any gate is dropped and added to `variants_missing`; a group counts as a **quartet** only if `orig, flip, dist, abl` all survive (or **triple** if `abl` unsupported).
11. **Oracle 2 extensions (SQ4, `solve2.py`)**: add `sk03` (path length in metres from pixel distances), `sk05`, `sk08` (orientation from perimeter side of the exit midpoint and the north arrow angle taken from `params`), `sk09` (count components of class 11), `sk10` (hazard added via `Overrides`), `sk11`, `sk12` (route verification re-implemented on the sparse graph; `verify_route2`), and the **`abl` path**: elements under class 12 are `unknown`; run both states; return `ANS_CBD` iff answers differ.

### C. Gates and baselines (SQ4, SQ5, SQ6)
12. **`g10_lexical_leak.py`** (build level): per skill, group items by question template id (store `template_id` in `Item.answer_aux["template_id"]` — **additive optional field, no schema bump**), compute mutual information between `template_id` (and a bag of first-5-token n-grams) and the gold class; permutation test (1,000 permutations, seeded); Holm correction across templates; fail if any p < 0.01 after correction; reason `LEXICAL_LEAK`.
13. **`g11_twin_validity.py`** (item level, run on each twin): `flip` → gold differs from `orig` and ID-buffer diff ≤ `FLIP_MAX_DIFF_FRAC` of the plan area, touching ≤2 elements; `dist` → gold equal and ≥1 changed element or visible cosmetic change; `abl` → gold `ANS_CBD`, possible-worlds answers differ across states, patch covers only the target element (class-12 pixels intersect only that element); `abl_ctrl` → possible-worlds answers equal; reason `TWIN_FAIL` with sub-code in `detail`.
14. **Register `G10`, `G11`** in `verify/gates/registry.py` (`BUILD_GATES`, `ITEM_GATES` for twins) and extend `G03` for `sk05`, `sk11`.
15. **Baselines:**
    - **`b01_blind.py`**, **`b02_image_swap.py`**: build the prompts (`B01`: text-only; `B02`: question + a different scene's image chosen by `rng`) and call `harness.runner.run_eval` with a baseline flag (`mode="blind"`/`"swap"`); evaluation happens in Phase 9 on 300 items each; here only the runner support and tests with the mock adapter.
    - **`learned.py`**: `train_and_eval(train_build, test_build) -> dict[str, BaselineResult]` for `B05_learned_text` (TF-IDF word 1–3-grams + `LogisticRegression`), `B06_learned_meta` (`GradientBoostingClassifier` on `n_rooms, n_exits, loop_density, n_blocked, n_hazards, north_deg, label lengths, option position of each exit string`), `B07_learned_imagestats` (16×16 grayscale thumbnail + 8-bin colour histogram → `LogisticRegression`); per skill; train on the **training build** (`--seed 5001 --n 2000`), test on the final build; leak rule from `validation-gates.md` §3.
    - **`analysis/shortcut_audit.py::run_shortcut_audit(train_build, test_build, out) -> ShortcutReport`** (SQ6) writes `baselines/B05…B07.json` and a one-page `reports/shortcut_audit.md`.

### D. Training build, final build, freeze (Tue 1 Dec)
16. **Mon night:** `make generate SEED=5001 N=2000` (training build; Tier 1; used only for learned baselines).
17. **Tue 12:00 (code complete):** all Tier-1 PRs merged; Tier-0 unchanged test passes; `make verify SEED=7 N=200` exits 0.
18. **Tue 15:00:** run shortcut audit on a candidate final build (`make generate SEED=7 N=400`). If any baseline leaks: fix the generator/sampler/templates, rebuild; repeat until clean or until **18:00**, whichever first; leftover leaks are documented in `LIMITATIONS.md` and on the card.
19. **Tue 19:00 (generator code freeze):** tag `audit-freeze` on the commit; add `scripts/check_freeze.sh` (fails if files under `families/evac/**`, `verify/oracle2/**`, `verify/gates/**`, `core/schemas.py` changed since the tag **when** env `AUDIT_CLAIM=1`; CI runs it on `main`); start the **final build overnight**: `make generate SEED=7 N=400` → `data/builds/b0007-t1`; then `make verify SEED=7 N=400 --strict`.

### E. Tests (named)
- `tests/e2e/test_tier0_unchanged.py::test_tier0_manifest_hash_unchanged` (Tier-0 build with `--tier 0` after Phase 7 equals the stored `tier0-freeze` manifest hash).
- `tests/unit/test_skills_tier1.py::test_sk03_tolerance`, `::test_sk05_unique_maximiser`, `::test_sk08_exactly_one_exit_on_side`, `::test_sk09_exact_count`, `::test_sk10_changes_gold_in_half`, `::test_sk11_double_margin`, `::test_sk12_accepts_any_optimal_route`.
- `tests/unit/test_verifier.py::test_accepts_optimal_routes_and_rejects_wall_crossing_hop`, `::test_rejects_blocked_door`, `::test_rejects_fire_room`, `::test_rejects_missing_start`, `::test_rejects_wrong_exit` (T-O1-04).
- `tests/unit/test_possible_worlds.py::test_decisive_vs_irrelevant_door` (T-O1-05), `::test_abl_requires_differing_answers`.
- `tests/unit/test_twins.py::test_flip_changes_gold`, `::test_dist_keeps_gold_and_changes_pixels`, `::test_flip_locality_leq_3pct` (EC-27), `::test_abl_patch_covers_only_target` (T-RND-04, EC-12), `::test_variants_missing_recorded`.
- `tests/unit/test_gates_tier1.py::test_g10_detects_planted_lexical_leak`, `::test_g11_known_bad_twins`.
- `tests/unit/test_degrade.py::test_levels_deterministic`, `::test_ocr_after_degradation_gate`.
- `tests/property/test_metamorphic.py::test_m1_mirror`, `::test_m2_rotate_north`, `::test_m3_rename_labels`, `::test_m4_translate`, `::test_m5_style_change_keeps_gold_and_oracle2`, `::test_m6_resolution`, `::test_m7_irrelevant_door` (M1–M7), `::test_p8_verifier_accepts_oracle_route`.
- `tests/unit/test_baselines_learned.py::test_no_scene_overlap_between_train_and_test` (T-BASE-02), `::test_learned_baseline_flags_planted_leak`.
- `tests/unit/test_faulty_worlds.py::test_attribution_labels` (T-HAR-05).

## Real-world engineering concerns

- **Do not regress Tier 0:** the unchanged-hash test is a hard gate for every Tier-1 PR.
- **Twin integrity:** edits are pure functions of `(scene, edit)`; edit choice uses `streams.questions` so twins are reproducible; never edit after the gates.
- **Selection bias:** twins are **never** chosen by model results; only oracle logic and gates decide.
- **Compute:** twins multiply renders per group (≈4×); keep workers ≤8, cache clean renders, reuse the `orig` image for `dist` when the edit is cosmetic in the ID-buffer only (still re-render the presentation image: it differs by design).
- **Statistical care in G10:** permutation test seeded from build id; Holm across templates; document the exact test in the code docstring.
- **Freeze discipline:** from 19:00 Tue any generator change forces a re-audit; use freeze-exception only for defects that would invalidate the dataset.

## Definition of done

- [ ] On a 400-scene Tier-1 build: ≥70% of groups are complete quartets (for `abl`-supported skills) or triples; `variants_missing` reasons reported in the funnel.
- [ ] Oracle 2 agreement ≥95% on 1,000 random Tier-1 items **per skill** (no skill below 90%); `G11` passes for 100% of accepted twins.
- [ ] `sk12` verifier tests pass; `abl` items: Oracle 1 and Oracle 2 both return `ANS_CBD`.
- [ ] `G10` finds no significant lexical leak on the candidate final build; `B05, B06, B07` are within noise of chance on every skill, **or** each leak is fixed and re-run, **or** documented in `LIMITATIONS.md` and flagged on the card.
- [ ] `make verify SEED=7 N=400 --strict` exits 0 on the final build; `tests/e2e/test_tier0_unchanged.py` passes.
- [ ] Tag `audit-freeze` pushed by **Tue 1 Dec 19:00**; `scripts/check_freeze.sh` wired into CI; final build exists at `data/builds/b0007-t1` with `MANIFEST.json`.
- [ ] CI green; tag `phase-7-done` (Wed 2 Dec, 08:00, after the overnight build verifies).

## Risks and blockers

| Risk | Mitigation |
|---|---|
| Twin yield low (decisive elements rare) | Bias blocked-door placement toward optimal routes in `force_answer`; accept triples; report completeness honestly |
| Oracle 2 for `abl`/`sk12` lags | Ship Tier-1 skills for which Oracle 2 passes the 90% floor; mark others `tier=1, audited=false` and exclude from inferential statistics (documented) |
| Learned baselines show a leak late | Fix by resampling/rebalancing (G08 quotas, option shuffling), not by editing items; re-run once; document any residual |
| Degradation breaks OCR | Cap audited level at 1 if level 2 fails G05 often; level 2 remains demo-only |
| Freeze slips | Hard stop 19:00; defects found later go to `docs/known-issues.md` unless they invalidate the dataset |

## Time budget

12% of build effort across Mon–Tue. **Cut first (in order):** `sketch` style → `sk09` → `sk08` → `blueprint` → degradation level 2 → `sk12` + verifier (and its Oracle 2). **Never cut:** `flip`, `dist`, `G11`, `abl`/`abl_ctrl` (the abstention findings), `B05–B07`, the freeze.

## Handoff

Phase 9 can assume: a frozen generator at tag `audit-freeze`, the final build `b0007-t1` verified, the training build for learned baselines, all gates and baselines implemented, attribution available. Phase 8 can assume twins and `abl` exist for the Variants tab. **Tag:** `audit-freeze` (Tue 1 Dec 19:00) and `phase-7-done`.

## Assumptions

- `template_id` is stored in `answer_aux` (additive, optional) instead of a new schema field to avoid a version bump after the freeze.
- Audited Tier-1 content includes degradation levels 1–2 only if `G05` passes on the final image; otherwise those items are not generated.
- `StyleParams`, `draw_patch`, `ShortcutReport` names are introduced by this plan.
