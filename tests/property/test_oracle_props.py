import math

from hypothesis import given, settings
from hypothesis import strategies as st

from evacfactory.core.schemas import Persona
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.layout import GenFail
from evacfactory.families.evac.oracle.graph import Overrides, exit_distances, rooms_cut_off
from evacfactory.families.evac.scene import sample_scene


@settings(max_examples=30, deadline=None)
@given(
    base_seed=st.integers(min_value=1, max_value=9999),
    index=st.integers(min_value=0, max_value=200),
)
def test_p1_blocking_monotone(base_seed: int, index: int) -> None:
    try:
        scene = sample_scene(base_seed, index, knobs=EvacKnobs(n_rooms=10))
    except GenFail:
        return
    d0 = exit_distances(scene, Persona.DEFAULT)
    open_doors = [d for d in scene.doors if not d.blocked and d.kind != "opening"]
    if not open_doors:
        return
    d1 = exit_distances(
        scene, Persona.DEFAULT, overrides=Overrides(toggle_blocked={open_doors[0].id})
    )
    for lbl in d0:
        assert d1[lbl] >= d0[lbl] - 1e-9


@settings(max_examples=30, deadline=None)
@given(
    base_seed=st.integers(min_value=1, max_value=9999),
    index=st.integers(min_value=0, max_value=200),
)
def test_p3_wheelchair_not_shorter(base_seed: int, index: int) -> None:
    try:
        scene = sample_scene(base_seed, index, knobs=EvacKnobs(n_rooms=10, n_stairs=1))
    except GenFail:
        return
    d_def = exit_distances(scene, Persona.DEFAULT)
    d_wc = exit_distances(scene, Persona.WHEELCHAIR)
    for lbl in d_def:
        assert d_wc[lbl] >= d_def[lbl] - 1e-9


@settings(max_examples=30, deadline=None)
@given(
    base_seed=st.integers(min_value=1, max_value=9999),
    index=st.integers(min_value=0, max_value=200),
)
def test_p6_removing_hazard_not_worse(base_seed: int, index: int) -> None:
    try:
        scene = sample_scene(base_seed, index, knobs=EvacKnobs(n_rooms=10, n_hazards=1))
    except GenFail:
        return
    haz_rooms = [r.id for r in scene.rooms if r.hazard == "fire"]
    if not haz_rooms:
        return
    d_haz = exit_distances(scene, Persona.DEFAULT)
    d_clear = exit_distances(
        scene, Persona.DEFAULT, overrides=Overrides(remove_hazard={haz_rooms[0]})
    )
    for lbl in d_haz:
        assert d_clear[lbl] <= d_haz[lbl] + 1e-9


def test_p7_cutoff_set_semantics() -> None:
    scene = sample_scene(7, 1, knobs=EvacKnobs(n_rooms=10, n_hazards=1, lift=True))
    cut = rooms_cut_off(scene, Persona.DEFAULT)
    for r in scene.rooms:
        if r.hazard == "fire" or r.kind.value == "lift":
            assert r.id not in cut
    _ = math.inf
