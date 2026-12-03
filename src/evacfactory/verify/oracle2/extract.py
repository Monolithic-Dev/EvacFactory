"""Pixel structure extraction from ID-buffer and flags for Oracle 2."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage

from evacfactory.verify.oracle2.idbuffer import (
    CLS_CORRIDOR,
    CLS_DOOR_BLOCKED,
    CLS_DOOR_OPEN,
    CLS_EXIT_BLOCKED,
    CLS_EXIT_OPEN,
    CLS_LIFT,
    CLS_MARKER_START,
    CLS_PATCH,
    CLS_ROOM,
    CLS_STAIR,
    FLAG_EXIT_STEPS,
    FLAG_FIRE,
    ElementIndex,
)


@dataclass
class RoomPx:
    id: str
    cls_code: int
    fire: bool
    component_id: int


@dataclass
class DoorPx:
    id: str
    cls_code: int
    is_exit: bool
    blocked: bool
    step_free: bool
    exit_label: str | None
    midpoint_px: tuple[float, float]
    rooms: list[str]


@dataclass
class Structure:
    rooms: dict[str, RoomPx]
    doors: dict[str, DoorPx]
    start_px: tuple[float, float] | None
    start_room_id: str | None
    px_per_cell: float
    unknown: set[str] = field(default_factory=set)


def extract_structure(
    idbuf: np.ndarray,
    flags: np.ndarray,
    px_per_cell: float,
    element_index: ElementIndex,
) -> Structure:
    """Extract room components, door adjacencies, midpoints, and start from ID-buffer."""
    cls_ch = idbuf[:, :, 0]
    idx_ch = (idbuf[:, :, 1].astype(np.int32) << 8) | idbuf[:, :, 2].astype(np.int32)

    # 1. Room components (classes 1..4)
    room_mask = (cls_ch >= CLS_ROOM) & (cls_ch <= CLS_LIFT)
    labeled_rooms, n_comp = ndimage.label(room_mask)

    comp_to_room: dict[int, str] = {}
    rooms: dict[str, RoomPx] = {}

    for comp_id in range(1, n_comp + 1):
        cmask = labeled_rooms == comp_id
        idxs = idx_ch[cmask]
        nonzero = idxs[idxs > 0]
        if len(nonzero) == 0:
            continue
        vals, counts = np.unique(nonzero, return_counts=True)
        dom_idx = int(vals[int(np.argmax(counts))])
        looked = element_index.lookup(dom_idx)
        if looked is None or looked[0] != "room":
            continue
        rid = looked[1]
        c_vals, c_counts = np.unique(cls_ch[cmask], return_counts=True)
        dom_cls = int(c_vals[int(np.argmax(c_counts))])
        is_fire = bool(np.any(flags[cmask] & FLAG_FIRE))
        comp_to_room[comp_id] = rid
        rooms[rid] = RoomPx(id=rid, cls_code=dom_cls, fire=is_fire, component_id=comp_id)

    # 2. Start marker (class 10)
    start_mask = cls_ch == CLS_MARKER_START
    start_px: tuple[float, float] | None = None
    start_room_id: str | None = None
    if np.any(start_mask):
        ys, xs = np.where(start_mask)
        start_px = (float(np.mean(xs)), float(np.mean(ys)))
        # Dilate start marker to find surrounding room component
        dil_start = ndimage.binary_dilation(start_mask, iterations=2)
        near_comps = labeled_rooms[dil_start]
        near_comps = near_comps[near_comps > 0]
        if len(near_comps) > 0:
            vals, counts = np.unique(near_comps, return_counts=True)
            dom_comp = int(vals[int(np.argmax(counts))])
            start_room_id = comp_to_room.get(dom_comp)

    # 3. Doors & exits (classes 6..9) grouped by unique 16-bit element index
    door_mask = (cls_ch >= CLS_DOOR_OPEN) & (cls_ch <= CLS_EXIT_BLOCKED)
    door_indices = np.unique(idx_ch[door_mask])
    doors: dict[str, DoorPx] = {}

    dil_iters = max(2, round(0.30 * px_per_cell) + 1)
    for d_idx_raw in door_indices:
        d_idx = int(d_idx_raw)
        if d_idx <= 0:
            continue
        looked = element_index.lookup(d_idx)
        if looked is None or looked[0] != "door":
            continue
        did = looked[1]
        dmask = door_mask & (idx_ch == d_idx)
        ys, xs = np.where(dmask)
        if len(xs) == 0:
            continue
        mx, my = float(np.mean(xs)), float(np.mean(ys))

        c_vals, c_counts = np.unique(cls_ch[dmask], return_counts=True)
        dom_cls = int(c_vals[int(np.argmax(c_counts))])
        is_exit = dom_cls in (CLS_EXIT_OPEN, CLS_EXIT_BLOCKED)
        blocked = dom_cls in (CLS_DOOR_BLOCKED, CLS_EXIT_BLOCKED)
        step_free = not bool(np.any(flags[dmask] & FLAG_EXIT_STEPS))

        # Find adjacent room components by dilating door pixels
        y0 = max(0, int(ys.min()) - dil_iters - 1)
        y1 = min(idbuf.shape[0], int(ys.max()) + dil_iters + 2)
        x0 = max(0, int(xs.min()) - dil_iters - 1)
        x1 = min(idbuf.shape[1], int(xs.max()) + dil_iters + 2)
        local_d = dmask[y0:y1, x0:x1]
        local_r = labeled_rooms[y0:y1, x0:x1]
        dil_d = ndimage.binary_dilation(local_d, iterations=dil_iters)
        touched = local_r[dil_d & (local_r > 0)]

        adj_rooms: list[str] = []
        if len(touched) > 0:
            vals, counts = np.unique(touched, return_counts=True)
            order = np.argsort(-counts)
            limit = 1 if is_exit else 2
            for k in order[:limit]:
                rid = comp_to_room.get(int(vals[int(k)]))
                if rid and rid not in adj_rooms:
                    adj_rooms.append(rid)

        doors[did] = DoorPx(
            id=did,
            cls_code=dom_cls,
            is_exit=is_exit,
            blocked=blocked,
            step_free=step_free,
            exit_label=element_index.exit_labels.get(did),
            midpoint_px=(mx, my),
            rooms=adj_rooms,
        )

    # 4. Unknown elements covered by CLS_PATCH (if any)
    unknown: set[str] = set()
    if np.any(cls_ch == CLS_PATCH):
        for eid, (kind, name) in element_index.idx_to_id.items():
            if kind == "door" and name not in doors:
                unknown.add(name)
            elif kind == "room" and name not in rooms:
                unknown.add(name)

    _ = CLS_CORRIDOR
    return Structure(
        rooms=rooms,
        doors=doors,
        start_px=start_px,
        start_room_id=start_room_id,
        px_per_cell=px_per_cell,
        unknown=unknown,
    )
