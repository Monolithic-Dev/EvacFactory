from hypothesis import given, settings
from hypothesis import strategies as st

from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.layout import GenFail
from evacfactory.families.evac.scene import sample_scene


@settings(max_examples=50, deadline=None)
@given(
    base_seed=st.integers(min_value=1, max_value=9999),
    index=st.integers(min_value=0, max_value=500),
    n_rooms=st.integers(min_value=6, max_value=30),
    archetype=st.sampled_from(["double_loaded", "cross"]),
)
def test_invariants_hold_for_random_seeds(
    base_seed: int,
    index: int,
    n_rooms: int,
    archetype: str,
) -> None:
    knobs = EvacKnobs(n_rooms=n_rooms, archetype=archetype)
    try:
        scene = sample_scene(base_seed, index, knobs=knobs)
    except GenFail:
        return
    assert scene.invariant_violations() == []
