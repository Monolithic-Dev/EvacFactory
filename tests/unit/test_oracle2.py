from pathlib import Path

import numpy as np

from evacfactory.core.schemas import AnswerType, Persona, Question, SkillId
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.render.cad import render_cad
from evacfactory.families.evac.sampler import TIER0_SKILLS
from evacfactory.families.evac.scene import sample_scene
from evacfactory.verify.oracle2 import Oracle2Impl
from evacfactory.verify.oracle2.compare import compare_answers


def test_golden_scenes_agree_with_expected(tmp_path: Path) -> None:
    o2 = Oracle2Impl()
    rng = np.random.default_rng(7)
    for idx in range(5):
        scene = sample_scene(7, idx, knobs=EvacKnobs(n_rooms=10, n_exits=3))
        res = render_cad(scene, tmp_path)
        struct = o2.extract_for_scene(scene, res.render_meta)
        from evacfactory.verify.oracle2.solve2 import solve as solve_px

        labels_by_room = {r.id: r.label for r in scene.rooms}
        for sid in (
            SkillId.SK01_REACHABILITY,
            SkillId.SK02_NEAREST_EXIT,
            SkillId.SK04_CUTOFF_SET,
            SkillId.SK06_PERSONA_ROUTE,
        ):
            sk = TIER0_SKILLS[sid]
            if sk.preconditions(scene):
                continue
            q = sk.build_question(scene, rng)
            g1 = sk.solve(scene, q)
            a2 = solve_px(struct, sid, sk.persona, {"labels_by_room": labels_by_room})
            cmp = compare_answers(sid, sk.answer_type, g1.answer, a2)
            assert cmp.agree, f"Disagree on idx={idx} {sid}: o1={g1.answer} o2={a2}"


def test_numeric_tolerance() -> None:
    cmp = compare_answers(SkillId.SK03_DISTANCE, AnswerType.NUMBER, 20.0, 20.4)
    assert cmp.agree is True
    cmp_bad = compare_answers(SkillId.SK03_DISTANCE, AnswerType.NUMBER, 20.0, 21.0)
    assert cmp_bad.agree is False
    _ = (Persona, Question)
