"""Special room assignment (stair, lift, lobby), fire hazards, and blocked doors."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import Door, Room, RoomKind
from evacfactory.families.evac.knobs import EvacKnobs


def assign_special_rooms(
    rooms: list[Room],
    doors: list[Door],
    knobs: EvacKnobs,
    rng: Any,
) -> None:
    """Assign stair, lift, and lobby room kinds in-place."""
    corridor_ids = {r.id for r in rooms if r.kind == RoomKind.CORRIDOR}
    adj_to_corridor: set[str] = set()
    rooms_with_exit: set[str] = set()
    for d in doors:
        if d.b == "OUT":
            rooms_with_exit.add(d.a)
        elif d.a in corridor_ids:
            adj_to_corridor.add(d.b)
        elif d.b in corridor_ids:
            adj_to_corridor.add(d.a)

    eligible_special = [
        r
        for r in rooms
        if r.kind == RoomKind.ROOM
        and (r.x1 - r.x0) >= 6
        and (r.y1 - r.y0) >= 6
        and r.id in adj_to_corridor
    ]
    # Keep at least 2 plain rooms so start marker & hazards have candidates
    max_special = max(0, len([r for r in rooms if r.kind == RoomKind.ROOM]) - 2)
    perm = list(rng.permutation(len(eligible_special))) if eligible_special else []

    assigned = 0
    for idx in perm:
        if assigned >= min(knobs.n_stairs, max_special):
            break
        eligible_special[int(idx)].kind = RoomKind.STAIR
        assigned += 1

    if knobs.lift and assigned < max_special:
        for idx in perm:
            cand = eligible_special[int(idx)]
            if cand.kind == RoomKind.ROOM:
                cand.kind = RoomKind.LIFT
                assigned += 1
                break

    for r in rooms:
        if r.kind == RoomKind.ROOM and r.id in rooms_with_exit:
            r.kind = RoomKind.LOBBY
            break


def assign_hazards(
    rooms: list[Room],
    n_hazards: int,
    rng: Any,
    protected_ids: set[str],
) -> None:
    """Assign `n_hazards` fire hazards to room/lobby rooms, excluding `protected_ids`."""
    if n_hazards <= 0:
        return
    candidates = [
        r
        for r in rooms
        if r.kind in (RoomKind.ROOM, RoomKind.LOBBY)
        and r.id not in protected_ids
        and r.hazard is None
    ]
    if not candidates:
        return
    perm = rng.permutation(len(candidates))
    for i in range(min(n_hazards, len(candidates))):
        candidates[int(perm[i])].hazard = "fire"


def assign_blocked(doors: list[Door], n_blocked: int, rng: Any) -> None:
    """Mark up to `n_blocked` non-opening doors as blocked."""
    if n_blocked <= 0:
        return
    candidates = [d for d in doors if d.kind != "opening" and not d.blocked]
    if not candidates:
        return
    perm = rng.permutation(len(candidates))
    for i in range(min(n_blocked, len(candidates))):
        candidates[int(perm[i])].blocked = True
