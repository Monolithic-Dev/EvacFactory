from hypothesis import given, settings
from hypothesis import strategies as st

from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.layout import GenFail
from evacfactory.families.evac.scene import sample_scene


@settings(max_examples=30, deadline=None)
@given(
    base_seed=st.integers(min_value=1, max_value=9999),
    index=st.integers(min_value=0, max_value=300),
)
def test_p4_rooms_tile_and_doors_on_walls(base_seed: int, index: int) -> None:
    try:
        scene = sample_scene(base_seed, index, knobs=EvacKnobs(n_rooms=12))
    except GenFail:
        return
    assert scene.invariant_violations() == []
