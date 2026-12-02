from evacfactory.core.constants import ANS_NO_EXIT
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
from evacfactory.families.evac.oracle.graph import exit_distances, rooms_cut_off


def _golden_decoy_and_wheelchair_scene() -> SceneSpec:
    # Start in R02 at (5, 10).
    # Exit A is on left wall of R02 at (0, 10), step_free=False (Steps), distance = 2.5m.
    # Exit B is on right wall of R01 at (20, 3), step_free=True (Ramp).
    # Door D01 connects R02 to R01 at (5, 6), dist from start=4 cells=2m, then to Exit B = hypot(15,3)*0.5=7.65m.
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
            Room(id="R03", kind=RoomKind.ROOM, x0=10, y0=6, x1=20, y1=16, label="Room 2"),
        ],
        doors=[
            Door(id="D01", a="R01", b="R02", wall=Wall(orient="h", line=6, t0=4, t1=6)),
            Door(
                id="D02",
                a="R01",
                b="R03",
                wall=Wall(orient="h", line=6, t0=14, t1=16),
                blocked=True,
            ),
            Door(
                id="D03",
                a="R02",
                b="OUT",
                wall=Wall(orient="v", line=0, t0=9, t1=11),
                exit_label="A",
                step_free=False,
            ),
            Door(
                id="D04",
                a="R01",
                b="OUT",
                wall=Wall(orient="v", line=20, t0=2, t1=4),
                exit_label="B",
                step_free=True,
            ),
        ],
        markers=[
            Marker(id="M01", kind=MarkerKind.YOU_ARE_HERE, room_id="R02", x=5.0, y=10.0),
        ],
    )


def test_all_golden_scenes() -> None:
    s = _golden_decoy_and_wheelchair_scene()
    assert s.invariant_violations() == []

    # Default persona: Exit A (2.5m) < Exit B (~9.65m)
    d_def = exit_distances(s, Persona.DEFAULT)
    assert min(d_def, key=lambda k: d_def[k]) == "A"

    # Wheelchair persona: Exit A is Steps (ineligible), must take Exit B
    d_wc = exit_distances(s, Persona.WHEELCHAIR)
    assert min(d_wc, key=lambda k: d_wc[k]) == "B"

    # Cut-off rooms: R03 (Room 2) has its only door D02 blocked
    assert rooms_cut_off(s, Persona.DEFAULT) == {"R03"}
    _ = ANS_NO_EXIT
