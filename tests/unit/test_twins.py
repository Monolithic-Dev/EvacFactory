from pathlib import Path

import numpy as np

from evacfactory.core.constants import ANS_CBD
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import SkillId, Variant
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.sampler import TIER0_SKILLS, Sampler, build_group
from evacfactory.families.evac.scene import sample_scene
from evacfactory.families.evac.twins import build_twins


def test_twins_flip_dist_abl_and_missing(tmp_path: Path) -> None:
    _ = tmp_path
    sampler = Sampler()
    found_flip = False
    found_dist = False
    found_abl = False
    for idx in range(1, 15):
        scene = sample_scene(7, idx, knobs=EvacKnobs(n_rooms=10, n_exits=3, n_hazards=0))
        rng = make_streams(scene_seed(7, idx)).questions
        sk = TIER0_SKILLS[SkillId.SK02_NEAREST_EXIT]
        item, _ = build_group(scene, sk, 1, "b0007-t1", rng, sampler)
        if item is None:
            continue
        twins = build_twins(scene, item, sk, np.random.default_rng(idx))
        if Variant.FLIP in twins:
            assert twins[Variant.FLIP].item.answer != item.answer
            found_flip = True
        if Variant.DIST in twins:
            assert twins[Variant.DIST].item.answer == item.answer
            found_dist = True
        if Variant.ABL in twins:
            assert twins[Variant.ABL].item.answer == ANS_CBD
            found_abl = True
        if found_flip and found_dist and found_abl:
            break
    assert found_flip and found_dist and found_abl
