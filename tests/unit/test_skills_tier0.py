import math

from evacfactory.core.constants import ANS_CBD, ANS_NO_EXIT
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import Persona
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.oracle.graph import exit_distances
from evacfactory.families.evac.questions.sk01_reachability import Sk01Reachability
from evacfactory.families.evac.questions.sk02_nearest_exit import Sk02NearestExit
from evacfactory.families.evac.questions.sk04_cutoff_set import Sk04CutoffSet
from evacfactory.families.evac.questions.sk06_persona_route import Sk06PersonaRoute
from evacfactory.families.evac.questions.sk07_hazard_route import Sk07HazardRoute
from evacfactory.families.evac.scene import sample_scene


def test_sk01_force_answer_no() -> None:
    scene = sample_scene(7, 1, knobs=EvacKnobs(n_rooms=10, loop_density=0.0))
    rng = make_streams(scene_seed(7, 1)).questions
    sk = Sk01Reachability()
    forced = sk.force_answer(scene, "No", rng)
    if forced is not None:
        assert not any(math.isfinite(d) for d in exit_distances(forced).values())


def test_sk02_gold_matches_oracle() -> None:
    scene = sample_scene(7, 2, knobs=EvacKnobs(n_rooms=12, n_exits=3, n_hazards=0))
    rng = make_streams(scene_seed(7, 2)).questions
    sk = Sk02NearestExit()
    q = sk.build_question(scene, rng)
    gold = sk.solve(scene, q)
    dists = exit_distances(scene, Persona.DEFAULT)
    finite = [(d, lbl) for lbl, d in dists.items() if math.isfinite(d)]
    if finite:
        assert gold.answer == f"Exit {min(finite)[1]}"
    else:
        assert gold.answer == ANS_NO_EXIT


def test_sk04_empty_set_allowed() -> None:
    scene = sample_scene(7, 3, knobs=EvacKnobs(n_rooms=10, n_blocked=0, n_exits=3))
    rng = make_streams(scene_seed(7, 3)).questions
    sk = Sk04CutoffSet()
    q = sk.build_question(scene, rng)
    gold = sk.solve(scene, q)
    assert isinstance(gold.answer, list)


def test_sk06_persona_sensitive_flag() -> None:
    scene = sample_scene(7, 4, knobs=EvacKnobs(n_rooms=12, n_exits=3, n_stairs=1))
    rng = make_streams(scene_seed(7, 4)).questions
    sk = Sk06PersonaRoute()
    q = sk.build_question(scene, rng)
    gold = sk.solve(scene, q)
    assert "persona_sensitive" in gold.answer_aux


def test_sk07_requires_hazard() -> None:
    scene_no_haz = sample_scene(7, 5, knobs=EvacKnobs(n_rooms=12, n_hazards=0))
    sk = Sk07HazardRoute()
    assert sk.preconditions(scene_no_haz) != []

    scene_haz = sample_scene(7, 5, knobs=EvacKnobs(n_rooms=12, n_hazards=1))
    assert sk.preconditions(scene_haz) == []


def test_score_off_option_incorrect() -> None:
    scene = sample_scene(7, 6, knobs=EvacKnobs(n_rooms=12))
    rng = make_streams(scene_seed(7, 6)).questions
    sk = Sk01Reachability()
    q = sk.build_question(scene, rng)
    gold = sk.solve(scene, q)
    ok, val, sev = sk.score(gold, "Maybe", scene)
    assert ok is False
    assert val == 0.0
    assert sev is not None
    ok2, val2, _ = sk.score(gold, f"  {gold.answer.lower()}  ", scene)
    assert ok2 is True
    assert val2 == 1.0
    _ = ANS_CBD
