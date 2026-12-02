"""Shared wall segment detection, interior door placement, and perimeter exit placement."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from evacfactory.core.constants import DOOR_WIDTH_CELLS
from evacfactory.core.schemas import Door, Room, RoomKind, Wall


@dataclass(frozen=True)
class Segment:
    a: str
    b: str
    orient: Literal["h", "v"]
    line: int
    t0: int
    t1: int

    @property
    def length(self) -> int:
        return self.t1 - self.t0


def shared_segments(rooms: list[Room]) -> list[Segment]:
    """Return sorted shared wall segments between adjacent rooms (integer coordinates)."""
    segs: list[Segment] = []
    n = len(rooms)
    for i in range(n):
        ra = rooms[i]
        for j in range(i + 1, n):
            rb = rooms[j]
            if ra.x1 == rb.x0 or rb.x1 == ra.x0:
                line = ra.x1 if ra.x1 == rb.x0 else rb.x0
                t0 = max(ra.y0, rb.y0)
                t1 = min(ra.y1, rb.y1)
                if t1 > t0:
                    segs.append(Segment(a=ra.id, b=rb.id, orient="v", line=line, t0=t0, t1=t1))
            elif ra.y1 == rb.y0 or rb.y1 == ra.y0:
                line = ra.y1 if ra.y1 == rb.y0 else rb.y0
                t0 = max(ra.x0, rb.x0)
                t1 = min(ra.x1, rb.x1)
                if t1 > t0:
                    segs.append(Segment(a=ra.id, b=rb.id, orient="h", line=line, t0=t0, t1=t1))
    segs.sort(key=lambda s: (s.orient, s.line, s.t0, s.a, s.b))
    return segs


def _door_fits(seg: Segment, width: int, existing: list[Door], rng: Any) -> tuple[int, int] | None:
    lo = seg.t0 + 1
    hi = seg.t1 - 1 - width
    if hi < lo:
        return None

    same_wall = [d for d in existing if d.wall.orient == seg.orient and d.wall.line == seg.line]
    candidates: list[int] = []
    for t0 in range(lo, hi + 1):
        t1 = t0 + width
        if all(t1 + 2 <= d.wall.t0 or t0 >= d.wall.t1 + 2 for d in same_wall):
            candidates.append(t0)
    if not candidates:
        return None
    pick = candidates[int(rng.integers(0, len(candidates)))]
    return pick, pick + width


def place_doors(rooms: list[Room], loop_density: float, label_density: int, rng: Any) -> list[Door]:
    """Place spanning interior doors, corridor openings, and loop doors."""
    room_map = {r.id: r for r in rooms}
    segs = shared_segments(rooms)
    min_seg_len = DOOR_WIDTH_CELLS[0] + 2
    eligible = [s for s in segs if s.length >= min_seg_len]

    placed: list[Door] = []
    used_pairs: set[tuple[str, str]] = set()

    def _add_door(
        seg: Segment,
        width: int,
        kind: Literal["single", "double", "opening"],
        swing: Literal["a_side", "b_side", "none"],
    ) -> bool:
        span = _door_fits(seg, width, placed, rng)
        if span is None and width > DOOR_WIDTH_CELLS[0]:
            span = _door_fits(seg, DOOR_WIDTH_CELLS[0], placed, rng)
            if kind == "double":
                kind = "single"
        if span is None:
            return False
        t0, t1 = span
        placed.append(
            Door(
                id="D00",
                a=seg.a,
                b=seg.b,
                wall=Wall(orient=seg.orient, line=seg.line, t0=t0, t1=t1),
                kind=kind,
                swing=swing,
                blocked=False,
                exit_label=None,
                step_free=True,
            )
        )
        pair = (min(seg.a, seg.b), max(seg.a, seg.b))
        used_pairs.add(pair)
        return True

    # 1. Corridor-corridor junctions -> opening (width 3, swing none)
    for seg in eligible:
        if (
            room_map[seg.a].kind == RoomKind.CORRIDOR
            and room_map[seg.b].kind == RoomKind.CORRIDOR
        ):
            _add_door(seg, 3, "opening", "none")

    # 2. Spanning connectivity: each non-corridor room gets a door to adjacent corridor or largest neighbour
    for r in sorted(rooms, key=lambda x: x.id):
        if r.kind == RoomKind.CORRIDOR:
            continue
        adj = [s for s in eligible if s.a == r.id or s.b == r.id]
        corridor_adj = [
            s
            for s in adj
            if room_map[s.b if s.a == r.id else s.a].kind == RoomKind.CORRIDOR
        ]
        ordered = sorted(corridor_adj, key=lambda s: -s.length) + sorted(
            [s for s in adj if s not in corridor_adj], key=lambda s: -s.length
        )
        for seg in ordered:
            pair = (min(seg.a, seg.b), max(seg.a, seg.b))
            if pair in used_pairs:
                break
            is_double = rng.random() < 0.30
            width = 3 if is_double else 2
            kind: Literal["single", "double"] = "double" if is_double else "single"
            swing: Literal["a_side", "b_side", "none"] = (
                "none" if label_density == 0 else ("a_side" if rng.random() < 0.5 else "b_side")
            )
            if _add_door(seg, width, kind, swing):
                break

    # 3. Loops between non-corridor rooms
    for seg in eligible:
        pair = (min(seg.a, seg.b), max(seg.a, seg.b))
        if pair in used_pairs:
            continue
        if (
            room_map[seg.a].kind != RoomKind.CORRIDOR
            and room_map[seg.b].kind != RoomKind.CORRIDOR
            and rng.random() < loop_density * 0.5
        ):
            is_double = rng.random() < 0.30
            width = 3 if is_double else 2
            kind = "double" if is_double else "single"
            swing = (
                "none" if label_density == 0 else ("a_side" if rng.random() < 0.5 else "b_side")
            )
            _add_door(seg, width, kind, swing)

    placed.sort(key=lambda d: (d.wall.orient, d.wall.line, d.wall.t0, d.a, d.b))
    for idx, d in enumerate(placed, start=1):
        d.id = f"D{idx:02d}"
    return placed


def place_exits(
    rooms: list[Room],
    doors: list[Door],
    w: int,
    h: int,
    n_exits: int,
    rng: Any,
) -> list[Door]:
    """Place `n_exits` perimeter exits spread across distinct sides where possible."""
    min_len = DOOR_WIDTH_CELLS[0] + 2
    # side: 0=top (y=0), 1=right (x=w), 2=bottom (y=h), 3=left (x=0)
    by_side: dict[int, list[Segment]] = {0: [], 1: [], 2: [], 3: []}
    for r in rooms:
        rw = r.x1 - r.x0
        rh = r.y1 - r.y0
        if r.y0 == 0 and rw >= min_len:
            by_side[0].append(Segment(a=r.id, b="OUT", orient="h", line=0, t0=r.x0, t1=r.x1))
        if r.x1 == w and rh >= min_len:
            by_side[1].append(Segment(a=r.id, b="OUT", orient="v", line=w, t0=r.y0, t1=r.y1))
        if r.y1 == h and rw >= min_len:
            by_side[2].append(Segment(a=r.id, b="OUT", orient="h", line=h, t0=r.x0, t1=r.x1))
        if r.x0 == 0 and rh >= min_len:
            by_side[3].append(Segment(a=r.id, b="OUT", orient="v", line=0, t0=r.y0, t1=r.y1))

    exits: list[Door] = []
    all_doors = list(doors)
    sides_order = [0, 1, 2, 3]
    perm = rng.permutation(4)
    sides_order = [sides_order[int(i)] for i in perm]

    labels = ["A", "B", "C", "D", "E"]
    side_ptr = 0
    attempts = 0
    while len(exits) < n_exits and attempts < 40:
        attempts += 1
        side = sides_order[side_ptr % 4]
        side_ptr += 1
        segs = by_side[side]
        if not segs:
            continue
        seg = segs[int(rng.integers(0, len(segs)))]
        span = _door_fits(seg, 3, all_doors, rng) or _door_fits(seg, 2, all_doors, rng)
        if span is None:
            continue
        t0, t1 = span
        lbl = labels[len(exits)]
        step_free = bool(rng.random() < 0.5)
        d = Door(
            id=f"D{len(all_doors) + 1:02d}",
            a=seg.a,
            b="OUT",
            wall=Wall(orient=seg.orient, line=seg.line, t0=t0, t1=t1),
            kind="double" if (t1 - t0) == 3 else "single",
            swing="none",
            blocked=False,
            exit_label=lbl,
            step_free=step_free,
        )
        exits.append(d)
        all_doors.append(d)

    if len(exits) >= 2 and not any(e.step_free for e in exits):
        exits[0].step_free = True

    return exits
