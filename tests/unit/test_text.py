import pytest

from evacfactory.verify.gates.text import nled


def test_nled_known_values() -> None:
    assert nled("Exit A", "Exit A") == 0.0
    assert nled("  Exit   A ", "exit a") == 0.0
    assert nled("Room 1", "Room 2") == pytest.approx(1.0 / 6.0)
    assert nled("abc", "xyz") == 1.0
