from evacfactory.core.schemas import Door, Persona, Room, RoomKind, Wall
from evacfactory.families.evac.oracle.persona import exit_allowed, room_allowed, rules_for


def test_wheelchair_excludes_stairs_and_step_exits() -> None:
    rules = rules_for(Persona.WHEELCHAIR)
    stair = Room(id="R1", kind=RoomKind.STAIR, x0=0, y0=0, x1=6, y1=6, label="Stairs")
    assert room_allowed(stair, rules) is False

    steps_exit = Door(
        id="D1",
        a="R1",
        b="OUT",
        wall=Wall(orient="h", line=0, t0=1, t1=3),
        exit_label="A",
        step_free=False,
    )
    ramp_exit = Door(
        id="D2",
        a="R1",
        b="OUT",
        wall=Wall(orient="h", line=0, t0=4, t1=6),
        exit_label="B",
        step_free=True,
    )
    assert exit_allowed(steps_exit, rules) is False
    assert exit_allowed(ramp_exit, rules) is True


def test_default_forbids_lift_and_fire() -> None:
    rules = rules_for(Persona.DEFAULT)
    lift = Room(id="R1", kind=RoomKind.LIFT, x0=0, y0=0, x1=6, y1=6, label="Lift")
    fire = Room(id="R2", kind=RoomKind.ROOM, x0=0, y0=0, x1=6, y1=6, label="Room 1", hazard="fire")
    stair = Room(id="R3", kind=RoomKind.STAIR, x0=0, y0=0, x1=6, y1=6, label="Stairs")
    assert room_allowed(lift, rules) is False
    assert room_allowed(fire, rules) is False
    assert room_allowed(stair, rules) is True
