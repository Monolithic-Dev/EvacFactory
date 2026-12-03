import numpy as np

from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.oracle.possible_worlds import (
    answers_across_states,
    decisive_elements,
    irrelevant_elements,
)
from evacfactory.families.evac.questions.sk02_nearest_exit import Sk02NearestExit
from evacfactory.families.evac.scene import sample_scene


def test_decisive_vs_irrelevant_door() -> None:
    sk = Sk02NearestExit()
    rng = np.random.default_rng(7)
    for idx in range(1, 20):
        scene = sample_scene(7, idx, knobs=EvacKnobs(n_rooms=10, n_exits=3, n_hazards=0))
        q = sk.build_question(scene, rng)
        decs = decisive_elements(sk, scene, q)
        irrels = irrelevant_elements(sk, scene, q)
        if decs and irrels:
            assert len(answers_across_states(sk, scene, q, decs[0])) > 1
            assert len(answers_across_states(sk, scene, q, irrels[0])) == 1
            return
    raise AssertionError("Expected at least one scene with decisive and irrelevant doors")
