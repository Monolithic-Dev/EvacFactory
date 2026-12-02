"""Oracle 1 networkx graph builder, Dijkstra distances, routes, and cut-off rooms."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import networkx as nx

from evacfactory.core.constants import CELL_M
from evacfactory.core.schemas import Door, MarkerKind, Persona, Room, RoomKind, SceneSpec
from evacfactory.families.evac.oracle.persona import exit_allowed, room_allowed, rules_for


@dataclass
class Overrides:
    toggle_blocked: set[str] = field(default_factory=set)
    add_hazard: set[str] = field(default_factory=set)
    remove_hazard: set[str] = field(default_factory=set)
    set_step_free: dict[str, bool] = field(default_factory=dict)
    unknown: set[str] = field(default_factory=set)


def door_midpoint(door: Door) -> tuple[float, float]:
    """Return (x, y) midpoint of `door` in cell coordinates."""
    mid = (door.wall.t0 + door.wall.t1) / 2.0
    if door.wall.orient == "v":
        return (float(door.wall.line), mid)
    return (mid, float(door.wall.line))


def _is_blocked(door: Door, ov: Overrides) -> bool:
    return (not door.blocked) if door.id in ov.toggle_blocked else door.blocked


def _is_room_allowed(room: Room, persona: Persona, ov: Overrides) -> bool:
    rules = rules_for(persona)
    if room.id in ov.add_hazard:
        return room_allowed(room, rules, hazard_override="fire")
    if room.id in ov.remove_hazard:
        return room_allowed(room, rules, hazard_override="none")
    return room_allowed(room, rules)


def build_graph(
    scene: SceneSpec,
    persona: Persona = Persona.DEFAULT,
    overrides: Overrides | None = None,
) -> nx.Graph:
    """Build weighted Euclidean door-midpoint graph for `scene` under `persona`."""
    ov = overrides or Overrides()
    rules = rules_for(persona)
    g = nx.Graph()

    start_markers = [m for m in scene.markers if m.kind == MarkerKind.YOU_ARE_HERE]
    if not start_markers:
        return g
    sm = start_markers[0]

    room_map = {r.id: r for r in scene.rooms}
    allowed_rooms = {r.id for r in scene.rooms if _is_room_allowed(r, persona, ov)}

    # Add start node "S"
    if sm.room_id in allowed_rooms:
        g.add_node("S", pos=(sm.x, sm.y), room_id=sm.room_id, is_exit=False, exit_label=None)

    # Collect open, allowed doors per room
    room_nodes: dict[str, list[str]] = {rid: [] for rid in allowed_rooms}
    if sm.room_id in allowed_rooms:
        room_nodes[sm.room_id].append("S")

    for d in sorted(scene.doors, key=lambda x: x.id):
        blocked = _is_blocked(d, ov)
        if d.b == "OUT":
            sf = ov.set_step_free.get(d.id, d.step_free)
            if not exit_allowed(d, rules, blocked_override=blocked, step_free_override=sf):
                continue
            if d.a not in allowed_rooms:
                continue
            pos = door_midpoint(d)
            g.add_node(d.id, pos=pos, room_id=d.a, is_exit=True, exit_label=d.exit_label)
            room_nodes[d.a].append(d.id)
        else:
            if blocked:
                continue
            if d.a not in allowed_rooms or d.b not in allowed_rooms:
                continue
            pos = door_midpoint(d)
            g.add_node(d.id, pos=pos, room_id=d.a, is_exit=False, exit_label=None)
            room_nodes[d.a].append(d.id)
            room_nodes[d.b].append(d.id)

    # Connect cliques inside each allowed room
    for rid in sorted(allowed_rooms):
        nodes = room_nodes[rid]
        for i in range(len(nodes)):
            u = nodes[i]
            pu = g.nodes[u]["pos"]
            for j in range(i + 1, len(nodes)):
                v = nodes[j]
                pv = g.nodes[v]["pos"]
                dist_m = math.hypot(pu[0] - pv[0], pu[1] - pv[1]) * CELL_M
                g.add_edge(u, v, weight=dist_m, room_id=rid)

    _ = room_map
    return g


def exit_distances(
    scene: SceneSpec,
    persona: Persona = Persona.DEFAULT,
    overrides: Overrides | None = None,
) -> dict[str, float]:
    """Return mapping exit_label -> shortest distance in metres (math.inf if unreachable)."""
    exits = [d for d in scene.doors if d.b == "OUT" and d.exit_label is not None]
    out: dict[str, float] = {str(d.exit_label): math.inf for d in exits}
    g = build_graph(scene, persona=persona, overrides=overrides)
    if "S" not in g:
        return out

    lengths = nx.single_source_dijkstra_path_length(g, "S", weight="weight")
    for d in exits:
        if d.id in lengths and d.exit_label is not None:
            out[d.exit_label] = float(lengths[d.id])
    return out


def best_route(
    scene: SceneSpec,
    persona: Persona,
    exit_label: str,
    overrides: Overrides | None = None,
) -> list[str]:
    """Return ordered list of door IDs along shortest path from 'S' to `exit_label`."""
    g = build_graph(scene, persona=persona, overrides=overrides)
    if "S" not in g:
        return []
    targets = [
        n
        for n, data in g.nodes(data=True)
        if data.get("is_exit") and data.get("exit_label") == exit_label
    ]
    if not targets:
        return []
    target = targets[0]
    if not nx.has_path(g, "S", target):
        return []
    path = nx.shortest_path(g, "S", target, weight="weight")
    return [str(n) for n in path if n != "S"]


def route_rooms(scene: SceneSpec, door_path: list[str]) -> list[str]:
    """Convert a sequence of door IDs from 'S' into ordered room IDs traversed."""
    start_markers = [m for m in scene.markers if m.kind == MarkerKind.YOU_ARE_HERE]
    if not start_markers:
        return []
    cur_room = start_markers[0].room_id
    rooms = [cur_room]
    door_map = {d.id: d for d in scene.doors}
    for did in door_path:
        d = door_map.get(did)
        if d is None or d.b == "OUT":
            continue
        nxt = d.b if d.a == cur_room else d.a
        if nxt != cur_room:
            rooms.append(nxt)
            cur_room = nxt
    return rooms


def rooms_cut_off(
    scene: SceneSpec,
    persona: Persona = Persona.DEFAULT,
    overrides: Overrides | None = None,
) -> set[str]:
    """Return IDs of non-fire, non-lift rooms with no path to any allowed exit."""
    ov = overrides or Overrides()
    rules = rules_for(persona)
    g = build_graph(scene, persona=persona, overrides=ov)

    # Identify all nodes connected to any exit node
    exit_nodes = [n for n, data in g.nodes(data=True) if data.get("is_exit")]
    reachable_nodes: set[str] = set()
    for en in exit_nodes:
        reachable_nodes.update(nx.node_connected_component(g, en))

    # Map each allowed room to its boundary nodes in g
    room_has_reachable_node: set[str] = set()
    for n in reachable_nodes:
        rid = g.nodes[n].get("room_id")
        if rid:
            room_has_reachable_node.add(rid)
    for d in scene.doors:
        if d.id in reachable_nodes:
            room_has_reachable_node.add(d.a)
            if d.b != "OUT":
                room_has_reachable_node.add(d.b)

    cut_off: set[str] = set()
    for r in scene.rooms:
        if r.kind == RoomKind.LIFT:
            continue
        # Exclude fire rooms (respecting overrides)
        if r.id in ov.add_hazard:
            continue
        if r.hazard == "fire" and r.id not in ov.remove_hazard:
            continue
        if r.kind == RoomKind.STAIR and not rules.allow_stairs:
            continue
        if r.id not in room_has_reachable_node:
            cut_off.add(r.id)
    return cut_off


def euclid_nearest_exit(scene: SceneSpec) -> str:
    """Return exit_label of straight-line nearest exit from start marker (ignores walls/blocks)."""
    start_markers = [m for m in scene.markers if m.kind == MarkerKind.YOU_ARE_HERE]
    exits = [d for d in scene.doors if d.b == "OUT" and d.exit_label is not None]
    if not start_markers or not exits:
        return ""
    sm = start_markers[0]
    best = min(
        exits,
        key=lambda d: (
            math.hypot(door_midpoint(d)[0] - sm.x, door_midpoint(d)[1] - sm.y),
            str(d.exit_label),
        ),
    )
    return str(best.exit_label)
