from evacfactory.core.schemas import AnswerType
from evacfactory.harness.parse import parse_answer


def test_valid_json() -> None:
    r = parse_answer('{"answer": "Exit A", "confidence": 0.85}', AnswerType.CHOICE)
    assert r.ok is True
    assert r.parsed == {"answer": "Exit A", "confidence": 0.85}


def test_json_with_prose() -> None:
    r = parse_answer(
        'Sure! Here is the answer:\n{"answer": "Yes", "confidence": 0.7}\nDone.', AnswerType.YES_NO
    )
    assert r.ok is True
    assert r.parsed == {"answer": "Yes", "confidence": 0.7}


def test_trailing_comma_fails() -> None:
    r = parse_answer('{"answer": "Exit A",}', AnswerType.CHOICE)
    assert r.ok is False
    assert r.reason == "invalid_json"


def test_wrong_types() -> None:
    r1 = parse_answer('{"answer": 123}', AnswerType.CHOICE)
    assert r1.ok is False
    assert r1.reason == "wrong_type"

    r2 = parse_answer('{"answer": "not a number"}', AnswerType.NUMBER)
    assert r2.ok is False
    assert r2.reason == "wrong_type"


def test_empty_output() -> None:
    r = parse_answer("   ", AnswerType.CHOICE)
    assert r.ok is False
    assert r.reason == "empty_output"


def test_refusal_text() -> None:
    r = parse_answer("I cannot help with that request.", AnswerType.CHOICE)
    assert r.ok is False
    assert r.reason == "no_json"
