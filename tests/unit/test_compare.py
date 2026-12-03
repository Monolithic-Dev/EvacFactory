from evacfactory.core.schemas import AnswerType, SkillId
from evacfactory.verify.oracle2.compare import compare_answers


def test_set_exact() -> None:
    assert (
        compare_answers(
            SkillId.SK04_CUTOFF_SET, AnswerType.SET, ["Room 1", "Room 2"], ["room 2", "Room  1"]
        ).agree
        is True
    )
    assert (
        compare_answers(SkillId.SK04_CUTOFF_SET, AnswerType.SET, ["Room 1"], ["Room 2"]).agree
        is False
    )


def test_choice_exact() -> None:
    assert (
        compare_answers(SkillId.SK02_NEAREST_EXIT, AnswerType.CHOICE, "Exit A", "exit a").agree
        is True
    )
    assert (
        compare_answers(SkillId.SK02_NEAREST_EXIT, AnswerType.CHOICE, "Exit A", "Exit B").agree
        is False
    )


def test_number_tolerance_edges() -> None:
    # tol = max(0.5, 0.02 * 100.0) = 2.0
    assert compare_answers(SkillId.SK03_DISTANCE, AnswerType.NUMBER, 100.0, 102.0).agree is True
    assert compare_answers(SkillId.SK03_DISTANCE, AnswerType.NUMBER, 100.0, 102.01).agree is False
