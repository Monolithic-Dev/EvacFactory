import numpy as np

from evacfactory.core.constants import MIN_ROOM_CELLS
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.layout import build_rooms


def test_rooms_tile_footprint() -> None:
    knobs = EvacKnobs(n_rooms=14, archetype="double_loaded")
    w, h, rooms = build_rooms(knobs, make_streams(scene_seed(7, 1)))
    grid = np.zeros((h, w), dtype=np.int32)
    for r in rooms:
        grid[r.y0 : r.y1, r.x0 : r.x1] += 1
    assert np.all(grid == 1)


def test_min_room_dimension() -> None:
    for arch in ("double_loaded", "cross"):
        knobs = EvacKnobs(n_rooms=16, archetype=arch)
        _, _, rooms = build_rooms(knobs, make_streams(scene_seed(11, 3)))
        for r in rooms:
            if r.kind.value != "corridor":
                assert (r.x1 - r.x0) >= MIN_ROOM_CELLS
                assert (r.y1 - r.y0) >= MIN_ROOM_CELLS


def test_retry_pool_fixed_draws() -> None:
    knobs = EvacKnobs(n_rooms=14)
    s1 = make_streams(scene_seed(7, 9))
    s2 = make_streams(scene_seed(7, 9))
    _, _, r1 = build_rooms(knobs, s1)
    _, _, r2 = build_rooms(knobs, s2)
    assert r1 == r2
    assert s1.layout.random() == s2.layout.random()
