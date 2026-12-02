import math

import pytest

from evacfactory.core.constants import CELL_M
from evacfactory.core.schemas import (
    Door,
    Grid,
    Knobs,
    Marker,
    MarkerKind,
    Persona,
    Room,
    RoomKind,
    SceneSpec,
    Wall,
)
from evacfactory.families.evac.oracle.graph import (
    Overrides,
    euclid_nearest_exit,
    exit_distances,
    rooms_cut_off,
)


def _toy_scene() -> SceneSpec:
    return SceneSpec(
        scene_id="evac-s0001-n0001",
        seed=1,
        base_seed=1,
        index=1,
        config_hash="sha256:0",
        knobs=Knobs(),
        grid=Grid(width=20, height=16),
        rooms=[
            Room(id="R01", kind=RoomKind.CORRIDOR, x0=0, y0=0, x1=20, y1=6, label="Corridor C1"),
            Room(id="R02", kind=RoomKind.ROOM, x0=0, y0=6, x1=10, y1=16, label="Room 1"),
            Room(
                id="R03",
                kind=RoomKind.ROOM,
                x0=10,
                y0=6,
                x1=20,
                y1=16,
                label="Room 2",
                hazard="fire",
            ),
        ],
        doors=[
            Door(id="D01", a="R01", b="R02", wall=Wall(orient="h", line=6, t0=4, t1=6)),
            Door(id="D02", a="R01", b="R03", wall=Wall(orient="h", line=6, t0=14, t1=16)),
            Door(
                id="D03",
                a="R01",
                b="OUT",
                wall=Wall(orient="v", line=0, t0=2, t1=4),
                exit_label="A",
            ),
            Door(
                id="D04",
                a="R01",
                b="OUT",
                wall=Wall(orient="v", line=20, t0=2, t1=4),
                exit_label="B",
                blocked=True,
            ),
        ],
        markers=[
            Marker(id="M01", kind=MarkerKind.YOU_ARE_HERE, room_id="R02", x=5.0, y=10.0),
        ],
    )


def test_distance_through_door_midpoints() -> None:
    s = _toy_scene()
    dists = exit_distances(s, Persona.DEFAULT)
    expected = (math.hypot(5.0 - 5.0, 10.0 - 6.0) + math.hypot(5.0 - 0.0, 6.0 - 3.0)) * CELL_M
    assert dists["A"] == pytest.approx(expected)


def test_blocked_door_removed() -> None:
    s = _toy_scene()
    dists = exit_distances(s, Persona.DEFAULT, overrides=Overrides(toggle_blocked={"D01"}))
    assert math.isinf(dists["A"])


def test_exit_blocked_unreachable() -> None:
    s = _toy_scene()
    dists = exit_distances(s, Persona.DEFAULT)
    assert math.isinf(dists["B"])


def test_rooms_cut_off_excludes_fire_and_lift() -> None:
    s = _toy_scene()
    cut = rooms_cut_off(s, Persona.DEFAULT, overrides=Overrides(toggle_blocked={"D01"}))
    assert "R02" in cut
    assert "R03" not in cut  # fire room excluded


def test_euclid_nearest_ignores_walls() -> None:
    s = _toy_scene()
    # Start at (5, 10) -> Exit A at (0, 3) is closer than Exit B at (20, 3)
    assert euclid_nearest_exit(s) == "A"
