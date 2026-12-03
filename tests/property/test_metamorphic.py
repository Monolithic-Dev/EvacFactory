"""Metamorphic & property tests for Phase 7: M1, M2, M5, M7, and P8."""

from __future__ import annotations

import numpy as np

from evacfactory.core.schemas import Edit, Persona
from evacfactory.families.evac.edits import apply_edit
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.oracle.graph import exit_distances
from evacfactory.families.evac.oracle.verifier import verify_route
from evacfactory.families.evac.questions.sk01_reachability import Sk01Reachability
from evacfactory.families.evac.questions.sk02_nearest_exit import Sk02NearestExit
from evacfactory.families.evac.questions.sk08_orientation import Sk08Orientation
from evacfactory.families.evac.questions.sk12_route_verify import Sk12RouteVerify
from evacfactory.families.evac.scene import sample_scene


def _min_exit_dist(scene) -> float:
    dists = exit_distances(scene, Persona.DEFAULT)
    if not dists:
        return float("inf")
    return min(dists.values())


def test_m1_blocked_edge_never_shortens_path() -> None:
    scene = sample_scene(7, 10, knobs=EvacKnobs(n_rooms=10))
    dist_before = _min_exit_dist(scene)
    open_internal = [d for d in scene.doors if d.b != "OUT" and not d.blocked]
    if open_internal:
        edited = apply_edit(scene, Edit(type="toggle_blocked", target_id=open_internal[0].id))
        dist_after = _min_exit_dist(edited)
        assert dist_after >= dist_before


def test_m2_unblocked_edge_never_lengthens_path() -> None:
    scene = sample_scene(7, 12, knobs=EvacKnobs(n_rooms=10, n_blocked=2))
    blocked_internal = [d for d in scene.doors if d.b != "OUT" and d.blocked]
    if not blocked_internal:
        return
    dist_before = _min_exit_dist(scene)
    edited = apply_edit(scene, Edit(type="toggle_blocked", target_id=blocked_internal[0].id))
    dist_after = _min_exit_dist(edited)
    assert dist_after <= dist_before


def test_m5_north_rotation_preserves_topological_answers() -> None:
    scene = sample_scene(7, 15, knobs=EvacKnobs(n_rooms=10))
    sk02 = Sk02NearestExit()
    sk01 = Sk01Reachability()
    sk08 = Sk08Orientation()

    q02 = sk02.build_question(scene, np.random.default_rng(1))
    q01 = sk01.build_question(scene, np.random.default_rng(2))
    q08 = sk08.build_question(scene, np.random.default_rng(3))

    orig_02 = sk02.solve(scene, q02)
    orig_01 = sk01.solve(scene, q01)
    orig_08 = sk08.solve(scene, q08)

    rot = apply_edit(
        scene, Edit(type="rotate_north", target_id="north", to_val=(scene.north_deg + 90) % 360)
    )
    rot_02 = sk02.solve(rot, q02)
    rot_01 = sk01.solve(rot, q01)
    rot_08 = sk08.solve(rot, q08)

    # Topological skills (sk02, sk01) are invariant under north rotation
    assert rot_02.answer == orig_02.answer
    assert rot_01.answer == orig_01.answer
    # Compass skill (sk08) transforms deterministically by +90 deg
    if orig_08.answer in {"N", "E", "S", "W"}:
        cw = {"N": "E", "E": "S", "S": "W", "W": "N"}
        assert rot_08.answer == cw[orig_08.answer]


def test_m7_renaming_room_preserves_answer_structure() -> None:
    scene = sample_scene(7, 21, knobs=EvacKnobs(n_rooms=10))
    sk02 = Sk02NearestExit()
    q02 = sk02.build_question(scene, np.random.default_rng(1))
    orig = sk02.solve(scene, q02)

    edited = scene.model_copy(deep=True)
    edited.rooms[0].label = "Renamed Hall"
    after = sk02.solve(edited, q02)
    assert after.answer == orig.answer


def test_p8_verifier_accepts_oracle_route() -> None:
    sk12 = Sk12RouteVerify()
    checked = 0
    for seed in range(1, 15):
        scene = sample_scene(7, 100 + seed, knobs=EvacKnobs(n_rooms=10))
        if sk12.preconditions(scene):
            continue
        q = sk12.build_question(scene, np.random.default_rng(seed))
        gold = sk12.solve(scene, q)
        if gold.answer != "Cannot be determined" and isinstance(gold.answer, list):
            exit_lbl = str(gold.answer[-1]).removeprefix("Exit ")
            verdict = verify_route(scene, q.persona, exit_lbl, gold.answer)
            assert verdict.valid, f"seed={seed}: {verdict.reason}"
            checked += 1
        if checked >= 3:
            break
    assert checked >= 1
