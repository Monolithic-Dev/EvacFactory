"""Sparse graph and Dijkstra solver for Oracle 2 (scipy.sparse only, no networkx)."""

from __future__ import annotations

import math

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra

from evacfactory.core.constants import CELL_M
from evacfactory.core.schemas import Persona
from evacfactory.verify.oracle2.extract import DoorPx, RoomPx, Structure
from evacfactory.verify.oracle2.idbuffer import CLS_LIFT, CLS_STAIR


def _room_allowed(room: RoomPx, persona: Persona) -> bool:
    if room.fire:
        return False
    if room.cls_code == CLS_LIFT:
        return False
    return not (room.cls_code == CLS_STAIR and persona == Persona.WHEELCHAIR)


def _door_allowed(door: DoorPx, persona: Persona) -> bool:
    if door.blocked:
        return False
    return not (door.is_exit and not door.step_free and persona == Persona.WHEELCHAIR)


def build_sparse_graph(
    structure: Structure,
    persona: Persona,
) -> tuple[csr_matrix, dict[str, int], dict[int, str]]:
    """Build CSR sparse weighted graph (in metres) from pixel-extracted `structure`."""
    node_names: list[str] = []
    node_pos: list[tuple[float, float]] = []
    room_nodes: dict[str, list[int]] = {
        rid: [] for rid, r in structure.rooms.items() if _room_allowed(r, persona)
    }

    if (
        structure.start_px is not None
        and structure.start_room_id is not None
        and structure.start_room_id in room_nodes
    ):
        s_idx = len(node_names)
        node_names.append("S")
        node_pos.append(structure.start_px)
        room_nodes[structure.start_room_id].append(s_idx)

    for did in sorted(structure.doors):
        d = structure.doors[did]
        if not _door_allowed(d, persona):
            continue
        if not any(rid in room_nodes for rid in d.rooms):
            continue
        if not d.is_exit and len(d.rooms) >= 2 and not all(rid in room_nodes for rid in d.rooms):
            continue
        d_idx = len(node_names)
        node_names.append(did)
        node_pos.append(d.midpoint_px)
        for rid in d.rooms:
            if rid in room_nodes:
                room_nodes[rid].append(d_idx)

    n = len(node_names)
    if n == 0:
        return csr_matrix((0, 0), dtype=np.float64), {}, {}

    rows: list[int] = []
    cols: list[int] = []
    weights: list[float] = []
    px_to_m = CELL_M / structure.px_per_cell

    for rid in sorted(room_nodes):
        nodes = room_nodes[rid]
        for i in range(len(nodes)):
            u = nodes[i]
            pu = node_pos[u]
            for j in range(i + 1, len(nodes)):
                v = nodes[j]
                pv = node_pos[v]
                w_m = math.hypot(pu[0] - pv[0], pu[1] - pv[1]) * px_to_m
                rows.extend((u, v))
                cols.extend((v, u))
                weights.extend((w_m, w_m))

    mat = csr_matrix((weights, (rows, cols)), shape=(n, n), dtype=np.float64)
    name_to_idx = {name: i for i, name in enumerate(node_names)}
    idx_to_name = dict(enumerate(node_names))
    return mat, name_to_idx, idx_to_name


def exit_distances_px(structure: Structure, persona: Persona) -> dict[str, float]:
    """Return exit_label -> shortest distance in metres (math.inf if unreachable)."""
    exits = [d for d in structure.doors.values() if d.is_exit and d.exit_label]
    out: dict[str, float] = {str(d.exit_label): math.inf for d in exits}
    mat, name_to_idx, _ = build_sparse_graph(structure, persona)
    if "S" not in name_to_idx:
        return out

    dists = dijkstra(mat, directed=False, indices=name_to_idx["S"])
    for d in exits:
        if d.id in name_to_idx and d.exit_label:
            val = float(dists[name_to_idx[d.id]])
            if math.isfinite(val):
                out[d.exit_label] = val
    return out


def rooms_cut_off_px(structure: Structure, persona: Persona) -> set[str]:
    """Return IDs of non-fire, non-lift rooms with no path to any allowed exit."""
    mat, name_to_idx, _ = build_sparse_graph(structure, persona)
    _, labels = connected_components(mat, directed=False) if mat.shape[0] > 0 else (0, np.array([]))

    exit_comps: set[int] = set()
    for d in structure.doors.values():
        if d.is_exit and d.id in name_to_idx:
            exit_comps.add(int(labels[name_to_idx[d.id]]))

    reachable_rooms: set[str] = set()
    for d in structure.doors.values():
        if d.id in name_to_idx and int(labels[name_to_idx[d.id]]) in exit_comps:
            reachable_rooms.update(d.rooms)

    cut_off: set[str] = set()
    for rid, r in structure.rooms.items():
        if r.fire or r.cls_code == CLS_LIFT:
            continue
        if r.cls_code == CLS_STAIR and persona == Persona.WHEELCHAIR:
            continue
        if rid not in reachable_rooms:
            cut_off.add(rid)
    return cut_off
