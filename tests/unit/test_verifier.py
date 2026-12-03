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
from evacfactory.families.evac.oracle.verifier import verify_route


def _verifier_scene() -> SceneSpec:
    return SceneSpec(
        scene_id="evac-s0001-n0001",
        seed=1,
        base_seed=1,
        index=1,
        config_hash="sha256:0",
        knobs=Knobs(),
        grid=Grid(width=24, height=16),
        rooms=[
            Room(id="R01", kind=RoomKind.CORRIDOR, x0=0, y0=0, x1=24, y1=6, label="Corridor C1"),
            Room(id="R02", kind=RoomKind.ROOM, x0=0, y0=6, x1=8, y1=16, label="Room 1"),
            Room(
                id="R03",
                kind=RoomKind.ROOM,
                x0=8,
                y0=6,
                x1=16,
                y1=16,
                label="Room 2",
                hazard="fire",
            ),
            Room(id="R04", kind=RoomKind.LIFT, x0=16, y0=6, x1=24, y1=16, label="Lift"),
        ],
        doors=[
            Door(id="D01", a="R01", b="R02", wall=Wall(orient="h", line=6, t0=3, t1=5)),
            Door(id="D02", a="R01", b="R03", wall=Wall(orient="h", line=6, t0=11, t1=13)),
            Door(
                id="D03",
                a="R01",
                b="OUT",
                wall=Wall(orient="v", line=24, t0=2, t1=4),
                exit_label="A",
            ),
            Door(
                id="D04",
                a="R01",
                b="OUT",
                wall=Wall(orient="v", line=0, t0=2, t1=4),
                exit_label="B",
                blocked=True,
            ),
        ],
        markers=[Marker(id="M01", kind=MarkerKind.YOU_ARE_HERE, room_id="R02", x=4.0, y=10.0)],
    )


def test_accepts_optimal_and_rejects_violations() -> None:
    s = _verifier_scene()
    assert (
        verify_route(s, Persona.DEFAULT, "A", ["Room 1", "Corridor C1", "Exit A"]).optimal is True
    )
    assert verify_route(s, Persona.DEFAULT, "A", ["Corridor C1", "Exit A"]).reason == "bad_start"
    assert verify_route(s, Persona.DEFAULT, "A", ["Room 1", "Exit A"]).reason == "exit_mismatch"
    assert (
        verify_route(s, Persona.DEFAULT, "A", ["Room 1", "Room 2", "Corridor C1", "Exit A"]).reason
        == "fire_room"
    )
    assert (
        verify_route(s, Persona.DEFAULT, "A", ["Room 1", "Lift", "Corridor C1", "Exit A"]).reason
        == "lift"
    )
    assert (
        verify_route(s, Persona.DEFAULT, "B", ["Room 1", "Corridor C1", "Exit B"]).reason
        == "blocked_door"
    )
