import numpy as np

from evacfactory.core.schemas import Marker, MarkerKind
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.questions.sk03_distance import Sk03Distance
from evacfactory.families.evac.questions.sk05_bottleneck import Sk05Bottleneck
from evacfactory.families.evac.questions.sk08_orientation import Sk08Orientation
from evacfactory.families.evac.questions.sk09_legend_count import Sk09LegendCount
from evacfactory.families.evac.questions.sk10_counterfactual import Sk10Counterfactual
from evacfactory.families.evac.questions.sk11_second_nearest import Sk11SecondNearest
from evacfactory.families.evac.questions.sk12_route_verify import Sk12RouteVerify
from evacfactory.families.evac.scene import sample_scene


def test_sk03_tolerance() -> None:
    scene = sample_scene(7, 1, knobs=EvacKnobs(n_rooms=10))
    sk = Sk03Distance()
    rng = np.random.default_rng(1)
    q = sk.build_question(scene, rng)
    gold = sk.solve(scene, q)
    assert sk.score(gold, gold.answer, scene)[0] is True
    assert sk.score(gold, gold.answer + 0.5, scene)[0] is True
    assert sk.score(gold, gold.answer + 50.0, scene)[0] is False


def test_sk05_unique_maximiser() -> None:
    sk = Sk05Bottleneck()
    for idx in range(1, 20):
        scene = sample_scene(7, idx, knobs=EvacKnobs(n_rooms=12, loop_density=0.0))
        if not sk.preconditions(scene):
            q = sk.build_question(scene, np.random.default_rng(idx))
            gold = sk.solve(scene, q)
            impacts = sorted(gold.answer_aux["newly_cut_off"], reverse=True)
            assert impacts[0] >= impacts[1] + 1
            break


def test_sk08_exactly_one_exit_on_side() -> None:
    sk = Sk08Orientation()
    for idx in range(1, 15):
        scene = sample_scene(7, idx, knobs=EvacKnobs(n_rooms=12, n_exits=3))
        if not sk.preconditions(scene):
            q = sk.build_question(scene, np.random.default_rng(idx))
            gold = sk.solve(scene, q)
            assert gold.answer.startswith("Exit ")
            break


def test_sk09_exact_count() -> None:
    scene = sample_scene(7, 1, knobs=EvacKnobs(n_rooms=10, n_extinguishers=3))
    scene.markers.append(
        Marker(id="M99", kind=MarkerKind.EXTINGUISHER, room_id=scene.rooms[0].id, x=2.5, y=2.5)
    )
    sk = Sk09LegendCount()
    q = sk.build_question(scene, np.random.default_rng(1))
    gold = sk.solve(scene, q)
    assert sk.score(gold, gold.answer)[0] is True
    assert sk.score(gold, gold.answer + 1.0)[0] is False


def test_sk10_counterfactual_and_sk11_and_sk12() -> None:
    sk10 = Sk10Counterfactual()
    sk11 = Sk11SecondNearest()
    sk12 = Sk12RouteVerify()
    rng = np.random.default_rng(7)
    for idx in range(1, 25):
        scene = sample_scene(7, idx, knobs=EvacKnobs(n_rooms=12, n_exits=4))
        if not sk10.preconditions(scene):
            g10 = sk10.solve(scene, sk10.build_question(scene, rng))
            assert "unedited_gold" in g10.answer_aux
        if not sk11.preconditions(scene):
            g11 = sk11.solve(scene, sk11.build_question(scene, rng))
            assert len(g11.answer_aux["ranked_distances"]) >= 3
        if not sk12.preconditions(scene):
            g12 = sk12.solve(scene, sk12.build_question(scene, rng))
            assert sk12.score(g12, g12.answer, scene)[0] is True
            break
