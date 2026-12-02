"""Marker placement: you_are_here start marker and fire extinguishers."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import Door, Marker, MarkerKind, Room, RoomKind


def _door_midpoint(d: Door) -> tuple[float, float]:
    mid = (d.wall.t0 + d.wall.t1) / 2.0
    return (float(d.wall.line), mid) if d.wall.orient == "v" else (mid, float(d.wall.line))


def place_start(rooms: list[Room], doors: list[Door], rng: Any) -> Marker:
    """Place a single `you_are_here` marker >=2 cells from walls and >=2 from door midpoints."""
    eligible = [
        r
        for r in rooms
        if r.kind in (RoomKind.ROOM, RoomKind.LOBBY, RoomKind.CORRIDOR)
        and r.hazard is None
        and (r.x1 - r.x0) >= 5
        and (r.y1 - r.y0) >= 5
    ]
    # Prefer non-corridor rooms
    non_cor = [r for r in eligible if r.kind != RoomKind.CORRIDOR]
    pool = non_cor if non_cor else eligible
    if not pool:
        raise ValueError("No eligible room for you_are_here marker")

    perm = rng.permutation(len(pool))
    for idx in perm:
        r = pool[int(idx)]
        room_doors = [_door_midpoint(d) for d in doors if d.a == r.id or d.b == r.id]
        xs = list(range(r.x0 + 2, r.x1 - 2))
        ys = list(range(r.y0 + 2, r.y1 - 2))
        if not xs or not ys:
            continue
        pts = [(i + 0.5, j + 0.5) for i in xs for j in ys]
        pt_perm = rng.permutation(len(pts))
        for pi in pt_perm:
            px, py = pts[int(pi)]
            if all((px - dx) ** 2 + (py - dy) ** 2 >= 4.0 for dx, dy in room_doors):
                return Marker(
                    id="M01",
                    kind=MarkerKind.YOU_ARE_HERE,
                    room_id=r.id,
                    x=px,
                    y=py,
                )

    # Fallback: centre of first eligible room
    r = pool[int(perm[0])]
    cx = float(int((r.x0 + r.x1) / 2)) + 0.5
    cy = float(int((r.y0 + r.y1) / 2)) + 0.5
    cx = max(r.x0 + 2.0, min(r.x1 - 2.0, cx))
    cy = max(r.y0 + 2.0, min(r.y1 - 2.0, cy))
    return Marker(id="M01", kind=MarkerKind.YOU_ARE_HERE, room_id=r.id, x=cx, y=cy)


def place_extinguishers(
    rooms: list[Room],
    existing: list[Marker],
    n: int,
    rng: Any,
) -> list[Marker]:
    """Place up to `n` fire extinguisher markers >=3 cells apart."""
    if n <= 0:
        return []
    eligible = [
        r
        for r in rooms
        if r.kind in (RoomKind.ROOM, RoomKind.LOBBY, RoomKind.CORRIDOR)
        and (r.x1 - r.x0) >= 3
        and (r.y1 - r.y0) >= 3
    ]
    if not eligible:
        return []
    placed: list[Marker] = []
    all_pts = [(m.x, m.y) for m in existing]
    for _ in range(n * 15):
        if len(placed) >= n:
            break
        r = eligible[int(rng.integers(0, len(eligible)))]
        px = float(int(rng.integers(r.x0 + 1, r.x1 - 1))) + 0.5
        py = float(int(rng.integers(r.y0 + 1, r.y1 - 1))) + 0.5
        if all((px - ox) ** 2 + (py - oy) ** 2 >= 9.0 for ox, oy in all_pts):
            mid = f"M{len(existing) + len(placed) + 1:02d}"
            placed.append(
                Marker(id=mid, kind=MarkerKind.EXTINGUISHER, room_id=r.id, x=px, y=py)
            )
            all_pts.append((px, py))
    return placed
