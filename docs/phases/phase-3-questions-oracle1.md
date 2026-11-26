# Phase 3: Questions & Oracle 1 (Tier 0 skills)

## Header

- **Goal (done means):** For any Tier-0 scene, the five Tier-0 skills (`sk01_reachability`, `sk02_nearest_exit`, `sk04_cutoff_set`, `sk06_persona_route`, `sk07_hazard_route`) build a question, compute its gold with **Oracle 1**, check preconditions and margin, honour class quotas and the Euclidean-decoy quota, and `generate_items(...)` yields `Item` records (no verification yet).
- **Squad:** **SQ3** (all code in this phase). SQ4 must **not** read `families/evac/oracle/**` (independence rule); SQ4 receives only the golden fixtures.
- **Window:** Fri 27 – Sun 29 Nov (graph oracle Fri; skills Sat; sampler and pilot support Sun morning). **Share:** 12%.
- **Preconditions:** Phase 1 done; Phase 2 preview (`phase-2-preview`, Fri night) so skills run on real `SceneSpec`s; until then use hand-written fixtures in `tests/golden/`.
- **Specs implemented:** `question-oracle-spec.md` §1–§4 and §8 (world model, routing graph, skill table rows for Tier-0 skills, margin rule, severity); `architecture.md` §5 step 3; `data-model.md` §3 (`Item` fields `answer`, `answer_aux`, `evidence`, `shortcut`, `difficulty`, `severity_rule`); `testing.md` §2 T-O1-01…03, P1–P3, P6, P7; `edge-cases.md` EC-18…EC-23.

## Task breakdown

### A. Golden fixtures first (Fri morning; **two people, independently, then compare**)
1. Create `tests/golden/scene_01.json … scene_20.json` (valid `SceneSpec`s, small, hand-drawn on paper first) and `tests/golden/expected.json` mapping `scene_id → {skill_id → gold}` for `sk01, sk02, sk04, sk06, sk07`. Rules: two authors compute answers independently from the rules in `question-oracle-spec.md` §1–§2 with a calculator; disagreements are resolved by re-reading the spec and, if the spec is ambiguous, patching the spec in the same PR. Include at least: a tie-free decoy case (straight-line nearest ≠ walking nearest), a wheelchair case where the nearest exit is "Steps", a fully cut-off start (`ANS_NO_EXIT`/"No"), a hazard-only blocking case, an empty `sk04` set and a 3-room `sk04` set.
2. Share `tests/golden/` with SQ4 immediately (they need it for Oracle 2).

### B. Oracle 1 (`families/evac/oracle/`)
3. **`persona.py`**
   - `@dataclass(frozen=True) class PersonaRules: allow_stairs: bool; allow_steps_exit: bool`
   - `rules_for(persona: Persona) -> PersonaRules` (`default`: stairs yes, step exits yes; `wheelchair`: no, no).
   - `room_allowed(room: Room, rules: PersonaRules) -> bool` (False for `lift`, for `hazard is not None`, for `stair` when `not allow_stairs`).
   - `exit_allowed(door: Door, rules) -> bool` (False if `door.blocked`, or `not door.step_free and not rules.allow_steps_exit`).
4. **`graph.py`** (`networkx`)
   - `@dataclass class Overrides: toggle_blocked: set[str]; add_hazard: set[str]; remove_hazard: set[str]; set_step_free: dict[str,bool]; unknown: set[str]` (empty default) used for edits and possible worlds.
   - `door_midpoint(door: Door) -> tuple[float,float]`.
   - `build_graph(scene, persona, overrides=None) -> nx.Graph`: node `"S"` at the start marker; one node per **open, allowed** door midpoint (exits only if `exit_allowed`); for each allowed room, connect every pair of nodes on its boundary (including `"S"` if inside) with weight = Euclidean distance in cells × `CELL_M`; nodes shared by two rooms join both rooms' cliques; exits are terminal nodes tagged `exit_label`.
   - `exit_distances(scene, persona, overrides=None) -> dict[str, float]` (label → metres, `math.inf` if unreachable) using `nx.single_source_dijkstra_path_length`.
   - `best_route(scene, persona, exit_label, overrides=None) -> list[str]` (door ids from `S`) and `route_rooms(scene, door_path) -> list[str]` (room ids in order).
   - `rooms_cut_off(scene, persona, overrides=None) -> set[str]`: room ids (non-fire, non-lift) with **no** path to any allowed exit (a room is "reachable" if some boundary node is connected to an exit node).
   - `euclid_nearest_exit(scene) -> str` (straight-line from the start marker to each exit midpoint; ignores blocked/hazard/persona; used only for decoys and `B03`).
5. **`possible_worlds.py`**: `worlds_for(scene, element_id) -> list[Overrides]` (door → open/blocked; exit door → also `step_free` True/False only if relevant; room → hazard on/off) and `answers_across_states(skill, scene, question, element_id) -> set[Answer]`. (Used in Phase 7; stub with signature and `NotImplementedError` today.)

### C. Skills (`families/evac/questions/`)
6. **`base.py`**
   - `@dataclass class Question: skill_id; text; options: list[str] | None; params: dict; persona: Persona; evidence: list[str]; severity_rule: str`
   - `@dataclass class Gold: answer: Answer; aux: dict`
   - `class BaseSkill` implementing shared helpers: `exit_options(scene, include_no_exit=True) -> list[str]` (`["Exit A", …, ANS_NO_EXIT, ANS_CBD]`, shuffled with `streams.questions`), `label(scene, room_id) -> str`, `margin_ok(distances: list[float]) -> bool` (`best + max(MARGIN_ABS_M, MARGIN_REL*best) <= runner_up`), `evidence_for_route(scene, door_path) -> list[str]` (route doors + start room + exit door + rooms on route).
7. **`paraphrase.py`**: `BANK: dict[SkillId, list[str]]` with 4–6 forms per Tier-0 skill (wording rules in `question-oracle-spec.md` §3; forms must be semantically identical and never name internal ids); `render_question(skill_id, params, rng) -> str`.
8. **Skills** — each file defines `class Skn(BaseSkill)` with `skill_id`, `answer_type`, `tier`, `ablation_supported`, and methods `preconditions`, `force_answer`, `build`, `gold`, `score` (signatures per `core/plugin.py::Skill`):
   - **`sk01_reachability.py`:** answer type `yes_no`; options `["Yes","No",ANS_CBD]`; gold = `"Yes"` iff any `exit_distances` finite for `default`; `force_answer(scene, "No", rng)` blocks a minimum edge cut (use `nx.minimum_edge_cut` on the door graph between `S` and an artificial super-sink; if the cut >3 doors, add a hazard instead); `force_answer(scene,"Yes", rng)` unblocks doors until reachable; severity rule `reachability`.
   - **`sk02_nearest_exit.py`:** precondition `n_hazards==0`, ≥2 exits, ≥1 reachable; gold = argmin finite `exit_distances` (`"Exit X"`), `ANS_NO_EXIT` if none finite (≤10% by quota); `G03` margin via `margin_ok` on the two smallest finite distances; `shortcut.euclid_nearest = f"Exit {euclid_nearest_exit(scene)}"`; severity rule `exit_choice`.
   - **`sk04_cutoff_set.py`:** `answer_type="set"`, `options=None`; gold = sorted room labels from `rooms_cut_off(...)`, `[]` allowed; score = set equality after `normalise_label` (casefold, collapse spaces); severity rule `cutoff_set` (missing room ⇒ critical; extra room ⇒ major).
   - **`sk06_persona_route.py`:** `persona=wheelchair`; text states the persona rules; gold = argmin of wheelchair distances, `ANS_NO_EXIT` ≤15%; computes `default_gold` as well and stores `answer_aux["default_gold"]` and `persona_sensitive = (gold != default_gold)`; margin rule on the wheelchair-feasible exits; severity `exit_choice`.
   - **`sk07_hazard_route.py`:** precondition `n_hazards ≥ 1`; same gold as `sk02` (hazards already excluded by the graph); `ANS_NO_EXIT` ≤10%.
   - **Scoring (`Skill.score`) for all five:** return `Score(correct, score_value, severity)`; normalisation of option strings (trim, casefold, collapse whitespace); anything not in `options` ⇒ incorrect with `off_option=True` (EC-30).
9. **`difficulty.py`**: `item_difficulty(scene, knobs, route_rooms: int | None) -> Difficulty` = scene part (`knobs`) + `0.15*hops_norm` (`hops_norm=min(1,(route_rooms-2)/8)`, 0 if None); `band_of(score) -> Band` using `BAND_EDGES`.

### D. Sampler and orchestration
10. **`sampler.py`**
    - `@dataclass class Quotas`: per skill, target class proportions (`sk01` Yes/No 50/50; `sk02/06/07` exit-letter uniform, `ANS_NO_EXIT` ≤10–15%; `sk04` set-size buckets `{0:.15,1:.30,2:.30,3:.25}`), `decoy_min=0.5` for `sk02/06/07` in medium/hard, `persona_sensitive_min=0.5` for `sk06`.
    - `class Sampler`: keeps counters; `accept(skill_id, gold_class, band, euclid_differs, persona_sensitive) -> bool` (rejects items that would exceed a class quota or fall behind the decoy/persona minimum); `plan_skills(scene, rng, tier) -> list[SkillId]` (2–4 compatible skills per scene; Tier 0 set only).
    - `build_group(scene, skill, rng, sampler) -> Item | None`: preconditions → optional `force_answer` → `build` → `gold` → margin check → fill `Item` (ids per `project-structure.md` §2: `group_id=f"{scene.scene_id}-q{qidx:02d}"`, `item_id=f"{group_id}-orig"`), `shortcut` (`euclid_nearest`, `euclid_differs`, `first_option`, `last_option`, `majority_class` filled later), `difficulty`, `evidence`, `severity_rule`, `oracle.o1_answer`, `tier`, `audited`, `generator_version=git_short_hash()`.
11. **`src/evacfactory/pipeline.py` (first version)**
    - `generate_items(base_seed:int, n:int, tier:int, skills: list[SkillId] | None = None, knobs: EvacKnobs | None = None, band: Band | None = None) -> Iterator[ItemBundle]` where `ItemBundle = (scene, items, rejections)`; per scene: `sample_scene` → `plan_skills` → `build_group` for each; rejections carry reason codes `PRECOND_FAIL`, `MARGIN_FAIL`, `QUOTA_SKIP`, `GEN_FAIL`.
    - `cli.py build` gains `--no-verify` and writes `scenes.jsonl`, `items.jsonl`, `rejections.jsonl` and images into `--out` (using Phase 2 `render_cad`). Full orchestration comes in Phase 6.
12. **`scripts/pilot_build.py`**: `python scripts/pilot_build.py --seed 11 --n 150 --out data/builds/pilot` = `build --no-verify` with a stratified band mix (50 easy/medium/hard) so Phase 5 can run the pilot Sunday morning.

### E. Tests (named)
- `tests/golden/test_oracle1_golden.py::test_all_golden_scenes` (parametrised by scene and skill; T-O1-01).
- `tests/unit/test_persona.py::test_wheelchair_excludes_stairs_and_step_exits` (T-O1-02), `::test_default_forbids_lift_and_fire`.
- `tests/unit/test_graph.py::test_distance_through_door_midpoints`, `::test_blocked_door_removed`, `::test_exit_blocked_unreachable`, `::test_rooms_cut_off_excludes_fire_and_lift`, `::test_euclid_nearest_ignores_walls`.
- `tests/unit/test_margin.py::test_margin_rule_boundary` (exactly at threshold passes; just below fails) and `::test_sk02_rejects_ties` (T-O1-03, EC-18).
- `tests/unit/test_skills_tier0.py::test_sk01_force_answer_no`, `::test_sk02_gold_matches_oracle`, `::test_sk04_empty_set_allowed`, `::test_sk06_persona_sensitive_flag`, `::test_sk07_requires_hazard`, `::test_score_off_option_incorrect`.
- `tests/unit/test_sampler.py::test_quotas_balance_over_500_scenes` (chi-square p ≥ 0.05 per skill), `::test_decoy_quota_medium_hard_ge_50pct`, `::test_persona_sensitive_ge_50pct`, `::test_no_exit_class_cap`.
- `tests/property/test_oracle_props.py::test_p1_blocking_monotone`, `::test_p2_adding_exit_not_worse`, `::test_p3_wheelchair_not_shorter`, `::test_p6_removing_hazard_not_worse`, `::test_p7_cutoff_set_semantics`.
- `tests/e2e/test_generate_items.py::test_generate_items_small` (n=20 yields items with gold and valid schema).

## Real-world engineering concerns

- **Independence:** never import from `verify/oracle2` here and never let SQ4 read this folder; golden fixtures are the only shared artefact.
- **Determinism:** stable iteration (`sorted`) over doors/rooms; use `streams.questions` only; options shuffled with the same stream so reruns reproduce order.
- **Correctness over speed:** a single wrong gold silently invalidates results; every gold also passes the golden suite and property tests.
- **Numerical safety:** compare distances with a small epsilon (`1e-9`) and use `math.inf`, never large sentinels.
- **Validation of external input:** model answers are parsed elsewhere (Phase 5); `Skill.score` must still handle arbitrary strings/lists/floats without raising (return incorrect, `off_option=True` or `parse_error=True`).
- **Observability:** every rejection logged with reason; sampler exposes `Sampler.stats()` (accepted/skipped per skill and class) for the pilot.

## Definition of done

- [ ] All 20 golden scenes pass for all five skills (100%).
- [ ] Property tests P1, P2, P3, P6, P7 pass at 500 examples.
- [ ] On a 500-scene run: per-skill class counts pass chi-square (p ≥ 0.05); decoy rate ≥50% in medium/hard for `sk02/06/07`; `ANS_NO_EXIT` ≤ cap; `sk04` size buckets within ±5 points of targets.
- [ ] `uv run evacfactory build --family evac --seed 1 --n 20 --tier 0 --no-verify --out data/builds/smoke` writes valid `items.jsonl` (all items validate against `Item`), images and `rejections.jsonl`.
- [ ] `python scripts/pilot_build.py --seed 11 --n 150 --out data/builds/pilot` completes in <10 minutes and yields ≥120 items across ≥4 skills.
- [ ] Margin rule enforced: no accepted `sk02/06/07` item violates `G03` (checked by a script over the smoke build).
- [ ] CI green; tag `phase-3-done`.

## Risks and blockers

| Risk | Mitigation |
|---|---|
| `force_answer` for `sk01` "No" is complex | Start with rejection sampling; fall back to adding a hazard around the start room; cap attempts at 30 per scene |
| Quotas make generation slow | Generate scenes in bulk and let the sampler reuse a scene for several skills; track yield per skill |
| Gold subtly wrong (door midpoint semantics) | Golden suite authored by two humans; property tests; Oracle 2 (Phase 4) is the second line of defence |
| Persona-sensitive items rare | Raise `p(step_free=False)` for exits to 0.6 and `n_stairs` to 1–2 in `sample_knobs` for wheelchair scenes |
| Spec ambiguity discovered | Patch the spec file in the **same PR**, announce in the channel, and tell SQ4 |

## Time budget

12% of build effort. **Cut first:** `sk04` set-size bucket tuning, `persona_sensitive_min`, extra paraphrase forms (keep 3 per skill). **Cut next:** `sk07` (keep `sk01, sk02, sk04, sk06` as the minimal Tier 0). **Never cut:** golden fixtures, margin rule, decoy quota, severity rules.

## Handoff

Phase 4 can assume: golden scenes exist; `Item.oracle.o1_answer` is filled; `shortcut.euclid_nearest` exists; margin/preconditions are enforced upstream. Phase 5 can assume: `scripts/pilot_build.py` yields pilot items. Phase 6 can assume `pipeline.generate_items` and `build --no-verify`. **Tag:** `phase-3-done` (Sun 29 Nov, by 10:00 so the pilot can run).

## Assumptions

- `sk04` counts corridors among rooms that can be cut off (they have labels); fire and lift rooms are excluded (`question-oracle-spec.md` §10).
- Function names (`build_graph`, `exit_distances`, `rooms_cut_off`, `generate_items`, `build_group`) are introduced by this plan and reused verbatim in Phases 4–8.
- Pilot mix of bands is an implementation choice; the bands themselves come only from knobs.
