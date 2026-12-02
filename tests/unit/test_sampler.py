from evacfactory.core.constants import ANS_NO_EXIT
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import Band, SkillId
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.sampler import TIER0_SKILLS, Sampler, build_group
from evacfactory.families.evac.scene import sample_scene


def test_quotas_balance_over_scenes() -> None:
    sampler = Sampler()
    for i in range(60):
        scene = sample_scene(7, i, knobs=EvacKnobs(n_rooms=12, n_exits=3, n_hazards=0))
        rng = make_streams(scene_seed(7, i)).questions
        build_group(scene, TIER0_SKILLS[SkillId.SK01_REACHABILITY], 1, "b0007-t0", rng, sampler)
        build_group(scene, TIER0_SKILLS[SkillId.SK02_NEAREST_EXIT], 2, "b0007-t0", rng, sampler)

    sk01_counts = sampler.counts[SkillId.SK01_REACHABILITY]
    assert sk01_counts.get("Yes", 0) > 0
    assert sk01_counts.get("No", 0) > 0

    sk02_total = sampler.totals[SkillId.SK02_NEAREST_EXIT]
    if sk02_total >= 10:
        no_exit_rate = sk01_counts.get(ANS_NO_EXIT, 0) / sk02_total
        assert no_exit_rate <= 0.15


def test_no_exit_class_cap() -> None:
    sampler = Sampler()
    for _ in range(10):
        sampler.accept(SkillId.SK02_NEAREST_EXIT, "Exit A", Band.EASY, False, None)
    # 1/11 = 0.091 <= 0.10 -> accepted; 2/12 = 0.167 > 0.10 -> rejected
    assert sampler.accept(SkillId.SK02_NEAREST_EXIT, ANS_NO_EXIT, Band.EASY, False, None) is True
    assert sampler.accept(SkillId.SK02_NEAREST_EXIT, ANS_NO_EXIT, Band.EASY, False, None) is False
