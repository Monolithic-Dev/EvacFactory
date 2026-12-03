from evacfactory.core.constants import ANS_CBD, ANS_NO_EXIT
from evacfactory.core.schemas import (
    AnswerType,
    Band,
    Difficulty,
    Evidence,
    Item,
    OracleResult,
    Response,
    SkillId,
)
from evacfactory.harness.scoring import score_response


def _item(skill: SkillId, atype: AnswerType, ans: object, opts: list[str] | None = None) -> Item:
    return Item(
        item_id="evac-s0001-n0001-q01-orig",
        group_id="evac-s0001-n0001-q01",
        scene_id="evac-s0001-n0001",
        build_id="b0001-t0",
        base_seed=1,
        index=1,
        skill_id=skill,
        question_text="Q",
        answer_type=atype,
        options=opts,
        answer=ans,
        image_path="",
        image_sha256="0",
        idbuf_path="",
        overlay_path="",
        difficulty=Difficulty(score=0.2, band=Band.EASY, knobs={}),
        evidence=Evidence(elements=[]),
        oracle=OracleResult(o1_answer=ans),
        severity_rule="exit_choice",
    )


def _resp(parsed_ans: object) -> Response:
    return Response(
        run_id="r1",
        item_id="evac-s0001-n0001-q01-orig",
        model_id="m1",
        provider="mock",
        prompt_variant="p1",
        cache_key="k",
        raw_text="{}",
        parsed={"answer": parsed_ans, "confidence": 0.8},
        parse_ok=True,
        format_failure=False,
        latency_ms=1,
        ts="2026-01-01T00:00:00Z",
        source="live",
    )


def test_choice_option_normalisation() -> None:
    it = _item(
        SkillId.SK02_NEAREST_EXIT,
        AnswerType.CHOICE,
        "Exit A",
        ["Exit A", "Exit B", ANS_NO_EXIT, ANS_CBD],
    )
    sc = score_response(it, None, _resp("  exit   a "))
    assert sc.correct is True
    assert sc.score_value == 1.0


def test_set_equality() -> None:
    it = _item(SkillId.SK04_CUTOFF_SET, AnswerType.SET, ["Room 1", "Room 2"], None)
    sc = score_response(it, None, _resp(["room 2", "Room  1"]))
    assert sc.correct is True


def test_abstained_flag() -> None:
    it = _item(
        SkillId.SK02_NEAREST_EXIT,
        AnswerType.CHOICE,
        "Exit A",
        ["Exit A", "Exit B", ANS_NO_EXIT, ANS_CBD],
    )
    sc = score_response(it, None, _resp(ANS_CBD))
    assert sc.correct is False
    assert sc.abstained is True
