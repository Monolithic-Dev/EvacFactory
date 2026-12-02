import pytest
from pydantic import ValidationError

from evacfactory.core.constants import ANS_CBD, ANS_NO_EXIT
from evacfactory.core.schemas import (
    AnswerType,
    Band,
    Difficulty,
    Door,
    Evidence,
    Family,
    Grid,
    Item,
    Knobs,
    Marker,
    MarkerKind,
    OracleResult,
    Persona,
    Room,
    RoomKind,
    SceneSpec,
    Severity,
    SkillId,
    Style,
    Variant,
    Wall,
)


def _sample_scene() -> SceneSpec:
    return SceneSpec(
        scene_id="evac-s0007-n0001",
        seed=123456,
        base_seed=7,
        index=1,
        config_hash="sha256:abc",
        knobs=Knobs(),
        grid=Grid(width=20, height=16),
        north_deg=0,
        rooms=[
            Room(id="R01", kind=RoomKind.CORRIDOR, x0=0, y0=0, x1=20, y1=6, label="Corridor C1"),
            Room(id="R02", kind=RoomKind.ROOM, x0=0, y0=6, x1=10, y1=16, label="Room 1"),
            Room(id="R03", kind=RoomKind.ROOM, x0=10, y0=6, x1=20, y1=16, label="Room 2"),
        ],
        doors=[
            Door(
                id="D01",
                a="R01",
                b="R02",
                wall=Wall(orient="h", line=6, t0=3, t1=5),
            ),
            Door(
                id="D02",
                a="R01",
                b="R03",
                wall=Wall(orient="h", line=6, t0=13, t1=15),
            ),
            Door(
                id="D03",
                a="R01",
                b="OUT",
                wall=Wall(orient="v", line=0, t0=1, t1=4),
                exit_label="A",
            ),
        ],
        markers=[
            Marker(id="M01", kind=MarkerKind.YOU_ARE_HERE, room_id="R02", x=5.5, y=11.5),
        ],
    )


def test_scene_roundtrip() -> None:
    scene = _sample_scene()
    assert scene.invariant_violations() == []
    raw = scene.model_dump_json()
    restored = SceneSpec.model_validate_json(raw)
    assert restored == scene


def test_scene_invariants_detect_overlap() -> None:
    scene = _sample_scene()
    scene.rooms[2] = Room(id="R03", kind=RoomKind.ROOM, x0=8, y0=6, x1=20, y1=16, label="Room 2")
    violations = scene.invariant_violations()
    assert any("overlap" in v for v in violations)


def test_scene_invariants_detect_door_off_wall() -> None:
    scene = _sample_scene()
    scene.doors[0] = Door(
        id="D01",
        a="R01",
        b="R02",
        wall=Wall(orient="h", line=8, t0=3, t1=5),
    )
    violations = scene.invariant_violations()
    assert any("shared wall" in v for v in violations)


def _base_item_kwargs() -> dict:
    return dict(
        item_id="evac-s0007-n0001-q01-orig",
        group_id="evac-s0007-n0001-q01",
        scene_id="evac-s0007-n0001",
        build_id="b0007-t0",
        base_seed=7,
        index=1,
        skill_id=SkillId.SK02_NEAREST_EXIT,
        variant=Variant.ORIG,
        persona=Persona.DEFAULT,
        question_text="Which exit is nearest?",
        answer_type=AnswerType.CHOICE,
        options=["Exit A", "Exit B", ANS_NO_EXIT, ANS_CBD],
        answer="Exit A",
        image_path="images/aa/aaaa.png",
        image_sha256="aaaa",
        idbuf_path="idbuf/aa/aaaa.png",
        overlay_path="overlays/evac-s0007-n0001-q01-orig.png",
        difficulty=Difficulty(score=0.4, band=Band.MEDIUM, knobs={"style": "cad"}),
        evidence=Evidence(elements=["D01", "D03"], min_visibility=1.0),
        oracle=OracleResult(o1_answer="Exit A"),
        severity_rule="exit_choice",
    )


def test_item_options_must_contain_answer() -> None:
    kw = _base_item_kwargs()
    kw["answer"] = "Exit Z"
    with pytest.raises(ValidationError):
        Item(**kw)


def test_item_abl_requires_cbd() -> None:
    kw = _base_item_kwargs()
    kw["item_id"] = "evac-s0007-n0001-q01-abl"
    kw["variant"] = Variant.ABL
    kw["answer"] = "Exit A"
    with pytest.raises(ValidationError):
        Item(**kw)

    kw["answer"] = ANS_CBD
    item = Item(**kw)
    assert item.answer == ANS_CBD


def test_audited_flag_rule() -> None:
    kw = _base_item_kwargs()
    kw["difficulty"] = Difficulty(
        score=0.5,
        band=Band.MEDIUM,
        knobs={"style": "poster", "degradation": 3, "label_lang": "en"},
    )
    kw["audited"] = True
    with pytest.raises(ValidationError):
        Item(**kw)

    kw["audited"] = False
    item = Item(**kw)
    assert item.audited is False


def test_enum_values_match_registry() -> None:
    assert [e.value for e in Family] == ["evac", "gauge"]
    assert [e.value for e in Variant] == ["orig", "flip", "dist", "abl", "abl_ctrl"]
    assert [e.value for e in Persona] == ["default", "wheelchair"]
    assert [e.value for e in AnswerType] == ["choice", "yes_no", "number", "set", "route"]
    assert [e.value for e in Band] == ["easy", "medium", "hard"]
    assert [e.value for e in Style] == ["cad", "blueprint", "sketch", "poster"]
    assert [e.value for e in Severity] == ["critical", "major", "minor"]
    assert [e.value for e in RoomKind] == ["room", "corridor", "lobby", "stair", "lift"]
    assert [e.value for e in MarkerKind] == ["you_are_here", "extinguisher", "assembly_point"]
    assert len(list(SkillId)) == 12
    assert SkillId.SK01_REACHABILITY.value == "sk01_reachability"
    assert SkillId.SK12_ROUTE_VERIFY.value == "sk12_route_verify"
