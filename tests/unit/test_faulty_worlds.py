"""Tests for Phase 7 faulty-world failure-mode attribution."""

from __future__ import annotations

from evacfactory.core.schemas import (
    AnswerType,
    Band,
    Difficulty,
    Evidence,
    Item,
    OracleResult,
    SkillId,
    Variant,
)
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.oracle.faulty_worlds import attribute
from evacfactory.families.evac.scene import sample_scene


def test_attribution_labels() -> None:
    scene = sample_scene(7, 11, knobs=EvacKnobs(n_rooms=10, n_exits=3))
    blocked_doors = [d for d in scene.doors if d.blocked and d.b == "OUT" and d.exit_label]
    open_exits = [d for d in scene.doors if not d.blocked and d.b == "OUT" and d.exit_label]
    if not blocked_doors or not open_exits:
        exits = [d for d in scene.doors if d.b == "OUT" and d.exit_label]
        exits[0].blocked = True
        exits[1].blocked = False
        blocked_doors = [exits[0]]
        open_exits = [exits[1]]

    gold_exit = f"Exit {open_exits[0].exit_label}"
    blocked_exit = f"Exit {blocked_doors[0].exit_label}"

    item = Item(
        item_id="fw1",
        group_id="grp-1",
        scene_id=scene.scene_id,
        build_id="b1",
        base_seed=7,
        index=0,
        skill_id=SkillId.SK02_NEAREST_EXIT,
        variant=Variant.ORIG,
        question_text="Which exit is nearest?",
        answer_type=AnswerType.CHOICE,
        options=["Cannot be determined", "No exit is reachable", gold_exit, blocked_exit],
        answer=gold_exit,
        image_path="images/s.png",
        image_sha256="0" * 64,
        idbuf_path="",
        overlay_path="",
        difficulty=Difficulty(score=0.5, band=Band.MEDIUM, knobs={}),
        evidence=Evidence(elements=[], min_visibility=1.0),
        oracle=OracleResult(o1_answer=gold_exit, o2_answer=gold_exit, o2_status="ok"),
        severity_rule="blocked_as_safety_critical",
    )

    from evacfactory.families.evac.oracle.faulty_worlds import fm_ignore_blocked

    pred_blk = fm_ignore_blocked(scene, item.persona) or blocked_exit
    tags = attribute(item, scene, pred_blk)
    assert "FM_IGNORE_BLOCKED" in tags or "FM_LAST_OPTION" in tags

    # Unmatched prediction returns FM_UNKNOWN
    assert attribute(item, scene, "No exit is reachable") == ["FM_UNKNOWN"]
