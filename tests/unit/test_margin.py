from evacfactory.families.evac.questions.base import margin_ok


def test_margin_rule_boundary() -> None:
    # best = 10.0 -> max(2.0, 1.0) = 2.0 -> runner_up must be >= 12.0
    assert margin_ok([10.0, 12.0]) is True
    assert margin_ok([10.0, 11.99]) is False
    # best = 30.0 -> max(2.0, 3.0) = 3.0 -> runner_up must be >= 33.0
    assert margin_ok([30.0, 33.0]) is True
    assert margin_ok([30.0, 32.99]) is False


def test_sk02_rejects_ties() -> None:
    assert margin_ok([15.0, 15.0]) is False
