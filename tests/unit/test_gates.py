from pathlib import Path

from evacfactory.core.plugin import GateContext
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import LabelBox, Room, RoomKind, SkillId
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.render.cad import render_cad
from evacfactory.families.evac.sampler import TIER0_SKILLS, Sampler, build_group
from evacfactory.families.evac.scene import sample_scene
from evacfactory.verify.gates.g01_schema import GATE as G01
from evacfactory.verify.gates.g02_precondition import GATE as G02
from evacfactory.verify.gates.g03_margin import GATE as G03
from evacfactory.verify.gates.g04_visibility import GATE as G04
from evacfactory.verify.gates.g06_oracle_agree import GATE as G06
from evacfactory.verify.gates.g07_min_stroke import GATE as G07
from evacfactory.verify.gates.g09_dedup import GATE as G09
from evacfactory.verify.gates.g12_determinism import GATE as G12


def test_each_gate_accepts_known_good_fixture(tmp_path: Path) -> None:
    scene = sample_scene(7, 1, knobs=EvacKnobs(n_rooms=10, n_exits=3, n_hazards=0))
    res = render_cad(scene, tmp_path)
    rng = make_streams(scene_seed(7, 1)).questions
    sampler = Sampler()
    item, rej = build_group(
        scene,
        TIER0_SKILLS[SkillId.SK01_REACHABILITY],
        1,
        "b0007-t0",
        rng,
        sampler,
        image_path=str(res.image_path.relative_to(tmp_path)),
        image_sha256=res.image_sha256,
    )
    assert item is not None, rej
    ctx = GateContext(
        scene=scene,
        item=item,
        render_meta=res.render_meta,
        image_path=res.image_path,
        accepted_items=[item],
        accepted_scenes={scene.scene_id: scene},
        build_dir=tmp_path,
    )
    for gate in (G01, G02, G03, G04, G06, G07, G09, G12):
        r = gate.check(ctx)
        assert r.passed, f"{gate.gate_id} failed: {r}"


def test_each_gate_rejects_known_bad_fixture(tmp_path: Path) -> None:
    scene = sample_scene(7, 2, knobs=EvacKnobs(n_rooms=10, n_exits=3, n_hazards=0))
    res = render_cad(scene, tmp_path)
    rng = make_streams(scene_seed(7, 2)).questions
    sampler = Sampler()
    item, _ = build_group(
        scene,
        TIER0_SKILLS[SkillId.SK01_REACHABILITY],
        1,
        "b0007-t0",
        rng,
        sampler,
        image_path=str(res.image_path.relative_to(tmp_path)),
        image_sha256=res.image_sha256,
    )
    assert item is not None

    # G01 bad: overlapping room
    bad_scene = scene.model_copy(deep=True)
    bad_scene.rooms.append(
        Room(id="R99", kind=RoomKind.ROOM, x0=0, y0=0, x1=6, y1=6, label="Overlap")
    )
    assert G01.check(GateContext(scene=bad_scene)).reason_code == "SCHEMA_FAIL"

    # G02 bad: sk07 on scene with n_hazards=0
    bad_item = item.model_copy(deep=True)
    bad_item.skill_id = SkillId.SK07_HAZARD_ROUTE
    assert G02.check(GateContext(scene=scene, item=bad_item)).reason_code == "PRECOND_FAIL"

    # G04 bad: legend mismatch
    bad_meta = res.render_meta.model_copy(deep=True)
    bad_meta.legend_items = []
    assert (
        G04.check(GateContext(scene=scene, item=item, render_meta=bad_meta)).reason_code
        == "LEGEND_MISMATCH"
    )

    # G06 bad: tampered o1_answer
    bad_o1 = item.model_copy(deep=True)
    bad_o1.oracle.o1_answer = "DefinitelyWrong"
    assert (
        G06.check(GateContext(scene=scene, item=bad_o1, render_meta=res.render_meta)).reason_code
        == "O2_DISAGREE"
    )

    # G07 bad: tiny label box
    bad_stroke_meta = res.render_meta.model_copy(deep=True)
    bad_stroke_meta.label_boxes = [LabelBox(element_id="R01", text="R1", bbox_px=[0, 0, 10, 4])]
    assert G07.check(GateContext(render_meta=bad_stroke_meta)).reason_code == "STROKE_FAIL"
