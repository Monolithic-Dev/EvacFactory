"""Route verifier for sk12_route_verify (question-oracle-spec.md §5)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from evacfactory.core.constants import CELL_M
from evacfactory.core.schemas import Door, MarkerKind, Persona, RoomKind, SceneSpec
from evacfactory.families.evac.oracle.graph import Overrides, door_midpoint, exit_distances
from evacfactory.families.evac.oracle.persona import exit_allowed, room_allowed, rules_for


@dataclass(frozen=True)
class RouteVerdict:
    valid: bool
    optimal: bool
    length_m: float
    reason: str | None = None


def _norm(s: str) -> str:
    return " ".join(s.strip().casefold().split())


def verify_route(
    scene: SceneSpec,
    persona: Persona,
    exit_label: str,
    route_labels: list[str],
    overrides: Overrides | None = None,
) -> RouteVerdict:
    """Verify a predicted room-label route ending with `'Exit <label>'`."""
    ov = overrides or Overrides()
    rules = rules_for(persona)
    if not route_labels or len(route_labels) < 2:
        return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="bad_start")

    sm = next((m for m in scene.markers if m.kind == MarkerKind.YOU_ARE_HERE), None)
    if sm is None:
        return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="bad_start")

    room_by_id = {r.id: r for r in scene.rooms}
    room_by_norm = {_norm(r.label): r for r in scene.rooms}
    start_room = room_by_id[sm.room_id]

    # Step 1: start room and exit label
    if _norm(route_labels[0]) != _norm(start_room.label):
        return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="bad_start")

    expected_exit = _norm(f"Exit {exit_label}")
    if _norm(route_labels[-1]) != expected_exit:
        return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="exit_mismatch")

    # Step 2 & 3: validate each room in path
    room_seq = []
    for lbl in route_labels[:-1]:
        r = room_by_norm.get(_norm(lbl))
        if r is None:
            return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="no_door")
        if r.hazard == "fire" or r.id in ov.add_hazard:
            return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="fire_room")
        if r.kind == RoomKind.LIFT:
            return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="lift")
        if not room_allowed(r, rules):
            return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="persona")
        room_seq.append(r)

    # DP over door choices between consecutive rooms
    def _is_blocked(d: Door) -> bool:
        return (not d.blocked) if d.id in ov.toggle_blocked else d.blocked

    dp: dict[tuple[float, float], float] = {(sm.x, sm.y): 0.0}
    for r_cur, r_nxt in zip(room_seq, room_seq[1:], strict=False):
        shared = [
            d
            for d in scene.doors
            if d.b != "OUT" and {d.a, d.b} == {r_cur.id, r_nxt.id}
        ]
        if not shared:
            return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="no_door")
        open_shared = [d for d in shared if not _is_blocked(d)]
        if not open_shared:
            return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="blocked_door")
        nxt_dp: dict[tuple[float, float], float] = {}
        for d in open_shared:
            mx, my = door_midpoint(d)
            best_cost = min(
                prev_cost + math.hypot(mx - px, my - py) * CELL_M
                for (px, py), prev_cost in dp.items()
            )
            nxt_dp[(mx, my)] = best_cost
        dp = nxt_dp

    # Final room to exit
    last_room = room_seq[-1]
    exits = [
        d
        for d in scene.doors
        if d.b == "OUT"
        and d.a == last_room.id
        and d.exit_label
        and d.exit_label.casefold() == exit_label.casefold()
    ]
    if not exits:
        return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="exit_mismatch")
    ex = exits[0]
    if _is_blocked(ex):
        return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="blocked_door")
    if not exit_allowed(ex, rules):
        return RouteVerdict(valid=False, optimal=False, length_m=math.inf, reason="persona")

    emx, emy = door_midpoint(ex)
    total_len = min(
        prev_cost + math.hypot(emx - px, emy - py) * CELL_M
        for (px, py), prev_cost in dp.items()
    )

    opt_dists = exit_distances(scene, persona=persona, overrides=ov)
    opt_len = opt_dists.get(exit_label.upper(), math.inf)
    optimal = math.isfinite(opt_len) and total_len <= opt_len + 0.5
    return RouteVerdict(
        valid=True,
        optimal=optimal,
        length_m=round(total_len, 3),
        reason=None if optimal else "suboptimal",
    )
