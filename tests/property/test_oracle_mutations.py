from pathlib import Path

from evacfactory.core.plugin import GateContext
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import SkillId
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.oracle import persona as o1_persona
from evacfactory.families.evac.render.cad import render_cad
from evacfactory.families.evac.sampler import TIER0_SKILLS, Sampler, build_group
from evacfactory.families.evac.scene import sample_scene
from evacfactory.verify.gates.g06_oracle_agree import GATE as G06


def test_o1_mutation_caught_by_g06(tmp_path: Path, monkeypatch) -> None:
    """Inject a bug into Oracle 1 (ignore blocked doors) and verify G06 catches affected items."""
    affected = 0
    caught = 0
    sampler = Sampler()

    for idx in range(25):
        scene = sample_scene(7, idx, knobs=EvacKnobs(n_rooms=12, n_exits=3, n_blocked=3))
        res = render_cad(scene, tmp_path)
        rng = make_streams(scene_seed(7, idx)).questions
        sk = TIER0_SKILLS[SkillId.SK02_NEAREST_EXIT]
        if sk.preconditions(scene):
            continue
        item_true, _ = build_group(scene, sk, 1, "b0007-t0", rng, sampler)
        if item_true is None:
            continue

        # Mutate Oracle 1 to ignore blocked doors
        monkeypatch.setattr(o1_persona, "exit_allowed", lambda door, rules, **kw: True)
        q = sk.build_question(scene, make_streams(scene_seed(7, idx)).questions)
        mut_gold = sk.solve(scene, q)
        monkeypatch.undo()

        if mut_gold.answer != item_true.answer:
            affected += 1
            mut_item = item_true.model_copy(deep=True)
            mut_item.oracle.o1_answer = mut_gold.answer
            g6 = G06.check(GateContext(scene=scene, item=mut_item, render_meta=res.render_meta))
            if not g6.passed:
                caught += 1

    if affected > 0:
        assert (caught / affected) >= 0.95
