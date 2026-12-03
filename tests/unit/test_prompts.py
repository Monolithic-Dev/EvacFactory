from evacfactory.core.constants import ANS_CBD, ANS_NO_EXIT
from evacfactory.core.schemas import (
    AnswerType,
    Band,
    Difficulty,
    Evidence,
    Item,
    OracleResult,
    SkillId,
)
from evacfactory.harness.prompts import answer_format_for, build_prompt, load_prompts


def test_variants_differ_but_same_semantics() -> None:
    it = Item(
        item_id="evac-s0001-n0001-q01-orig",
        group_id="evac-s0001-n0001-q01",
        scene_id="evac-s0001-n0001",
        build_id="b0001-t0",
        base_seed=1,
        index=1,
        skill_id=SkillId.SK02_NEAREST_EXIT,
        question_text="Which exit is nearest?",
        answer_type=AnswerType.CHOICE,
        options=["Exit A", "Exit B", ANS_NO_EXIT, ANS_CBD],
        answer="Exit A",
        image_path="",
        image_sha256="0",
        idbuf_path="",
        overlay_path="",
        difficulty=Difficulty(score=0.2, band=Band.EASY, knobs={}),
        evidence=Evidence(elements=[]),
        oracle=OracleResult(o1_answer="Exit A"),
        severity_rule="exit_choice",
    )
    prompts = load_prompts()
    b1 = build_prompt(it, "p1", prompts)
    b2 = build_prompt(it, "p2", prompts)
    b3 = build_prompt(it, "p3", prompts)
    assert b1.user_sha != b2.user_sha != b3.user_sha
    assert "Which exit is nearest?" in b1.user_text
    assert "Which exit is nearest?" in b2.user_text
    assert "Which exit is nearest?" in b3.user_text


def test_answer_format_per_type() -> None:
    assert "one option" in answer_format_for(AnswerType.CHOICE)
    assert "<number>" in answer_format_for(AnswerType.NUMBER)
    assert "Room 3" in answer_format_for(AnswerType.SET)
    assert "Corridor C1" in answer_format_for(AnswerType.ROUTE)
