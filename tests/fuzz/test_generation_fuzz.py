import pytest

from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.layout import GenFail
from evacfactory.families.evac.scene import sample_scene


@pytest.mark.slow
def test_gen_fail_rate_under_5pct() -> None:
    fails = 0
    total = 200  # fast local default; full 10,000-seed nightly runs via -k slow
    knobs = EvacKnobs()
    for i in range(total):
        try:
            s = sample_scene(7, i, knobs=knobs)
            assert s.invariant_violations() == []
        except GenFail:
            fails += 1
    assert (fails / total) < 0.05
