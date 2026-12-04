"""ID-buffer rasterizer for Oracle 2 (numpy + PIL only; no render/oracle imports)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from evacfactory.core.hashing import sha256_bytes
from evacfactory.core.io import ensure_dir
from evacfactory.core.schemas import MarkerKind, RoomKind, SceneSpec

CLS_ROOM = 1
CLS_CORRIDOR = 2
CLS_STAIR = 3
CLS_LIFT = 4
CLS_WALL = 5
CLS_DOOR_OPEN = 6
CLS_DOOR_BLOCKED = 7
CLS_EXIT_OPEN = 8
CLS_EXIT_BLOCKED = 9
CLS_MARKER_START = 10
CLS_MARKER_EXT = 11
CLS_PATCH = 12

FLAG_FIRE = 1
FLAG_EXIT_STEPS = 2


@dataclass(frozen=True)
class ElementIndex:
    """16-bit index mapping for rooms, doors, and markers in sorted ID order."""

    id_to_idx: dict[tuple[str, str], int]
    idx_to_id: dict[int, tuple[str, str]]
    exit_labels: dict[str, str]

    @classmethod
    def from_scene(cls, scene: SceneSpec) -> ElementIndex:
        id_to_idx: dict[tuple[str, str], int] = {}
        idx_to_id: dict[int, tuple[str, str]] = {}
        exit_labels: dict[str, str] = {}
        cur = 1
        for r in sorted(scene.rooms, key=lambda x: x.id):
            id_to_idx[("room", r.id)] = cur
            idx_to_id[cur] = ("room", r.id)
            cur += 1
        for d in sorted(scene.doors, key=lambda x: x.id):
            id_to_idx[("door", d.id)] = cur
            idx_to_id[cur] = ("door", d.id)
            if d.b == "OUT" and d.exit_label:
                exit_labels[d.id] = d.exit_label
            cur += 1
        for m in sorted(scene.markers, key=lambda x: x.id):
            id_to_idx[("marker", m.id)] = cur
            idx_to_id[cur] = ("marker", m.id)
            cur += 1
        return cls(id_to_idx=id_to_idx, idx_to_id=idx_to_id, exit_labels=exit_labels)

    def lookup(self, idx: int) -> tuple[str, str] | None:
        return self.idx_to_id.get(idx)


def _encode_idx(idx: int) -> tuple[int, int]:
    return (idx >> 8) & 0xFF, idx & 0xFF


def _room_cls(kind: RoomKind) -> int:
    return {
        RoomKind.ROOM: CLS_ROOM,
        RoomKind.LOBBY: CLS_ROOM,
        RoomKind.CORRIDOR: CLS_CORRIDOR,
        RoomKind.STAIR: CLS_STAIR,
        RoomKind.LIFT: CLS_LIFT,
    }[kind]


def rasterize(
    scene: SceneSpec,
    px_per_cell: float,
    origin_px: tuple[int, int],
    size_px: tuple[int, int],
) -> tuple[np.ndarray, np.ndarray]:
    """Rasterize `scene` into `(idbuf[H,W,3], flags[H,W])` using numpy slicing."""
    w_px, h_px = size_px
    idbuf = np.zeros((h_px, w_px, 3), dtype=np.uint8)
    flags = np.zeros((h_px, w_px), dtype=np.uint8)

    elem_idx = ElementIndex.from_scene(scene)
    ox, oy = origin_px
    p = px_per_cell
    wall_px = max(2, round(0.30 * p))
    hw_lo = wall_px // 2
    hw_hi = wall_px - hw_lo

    def _clamp_box(x0: int, y0: int, x1: int, y1: int) -> tuple[int, int, int, int]:
        return max(0, x0), max(0, y0), min(w_px, x1), min(h_px, y1)

    # 1. Rooms
    for r in sorted(scene.rooms, key=lambda x: x.id):
        idx = elem_idx.id_to_idx[("room", r.id)]
        g_b, b_b = _encode_idx(idx)
        cls_code = _room_cls(r.kind)
        x0, y0, x1, y1 = _clamp_box(
            ox + int(round(r.x0 * p)),
            oy + int(round(r.y0 * p)),
            ox + int(round(r.x1 * p)),
            oy + int(round(r.y1 * p)),
        )
        idbuf[y0:y1, x0:x1] = (cls_code, g_b, b_b)
        if r.hazard == "fire":
            flags[y0:y1, x0:x1] |= FLAG_FIRE

    # 2. Walls (drawn over room boundaries)
    for r in sorted(scene.rooms, key=lambda x: x.id):
        rx0 = ox + int(round(r.x0 * p))
        ry0 = oy + int(round(r.y0 * p))
        rx1 = ox + int(round(r.x1 * p))
        ry1 = oy + int(round(r.y1 * p))
        for wx0, wy0, wx1, wy1 in (
            (rx0 - hw_lo, ry0 - hw_lo, rx1 + hw_hi, ry0 + hw_hi),
            (rx0 - hw_lo, ry1 - hw_lo, rx1 + hw_hi, ry1 + hw_hi),
            (rx0 - hw_lo, ry0 - hw_lo, rx0 + hw_hi, ry1 + hw_hi),
            (rx1 - hw_lo, ry0 - hw_lo, rx1 + hw_hi, ry1 + hw_hi),
        ):
            cx0, cy0, cx1, cy1 = _clamp_box(wx0, wy0, wx1, wy1)
            if cx1 > cx0 and cy1 > cy0:
                idbuf[cy0:cy1, cx0:cx1] = (CLS_WALL, 0, 0)

    # 3. Doors & Exits (overwrite wall strip)
    door_thick_pad = 1
    for d in sorted(scene.doors, key=lambda x: x.id):
        idx = elem_idx.id_to_idx[("door", d.id)]
        g_b, b_b = _encode_idx(idx)
        if d.b == "OUT":
            cls_code = CLS_EXIT_BLOCKED if d.blocked else CLS_EXIT_OPEN
        else:
            cls_code = CLS_DOOR_BLOCKED if d.blocked else CLS_DOOR_OPEN

        if d.wall.orient == "h":
            x0 = ox + int(round(d.wall.t0 * p))
            x1 = ox + int(round(d.wall.t1 * p))
            ly = oy + int(round(d.wall.line * p))
            y0, y1 = ly - hw_lo - door_thick_pad, ly + hw_hi + door_thick_pad
        else:
            lx = ox + int(round(d.wall.line * p))
            x0, x1 = lx - hw_lo - door_thick_pad, lx + hw_hi + door_thick_pad
            y0 = oy + int(round(d.wall.t0 * p))
            y1 = oy + int(round(d.wall.t1 * p))

        cx0, cy0, cx1, cy1 = _clamp_box(x0, y0, x1, y1)
        if cx1 > cx0 and cy1 > cy0:
            idbuf[cy0:cy1, cx0:cx1] = (cls_code, g_b, b_b)
            if d.b == "OUT" and not d.step_free:
                flags[cy0:cy1, cx0:cx1] |= FLAG_EXIT_STEPS

    # 4. Markers
    rad = max(2, int(round(p * 0.35)))
    for m in sorted(scene.markers, key=lambda x: x.id):
        idx = elem_idx.id_to_idx[("marker", m.id)]
        g_b, b_b = _encode_idx(idx)
        cls_code = CLS_MARKER_START if m.kind == MarkerKind.YOU_ARE_HERE else CLS_MARKER_EXT
        mx = ox + int(round(m.x * p))
        my = oy + int(round(m.y * p))
        cx0, cy0, cx1, cy1 = _clamp_box(mx - rad, my - rad, mx + rad + 1, my + rad + 1)
        if cx1 > cx0 and cy1 > cy0:
            idbuf[cy0:cy1, cx0:cx1] = (cls_code, g_b, b_b)

    # 5. Patch (ablation)
    if scene.patch is not None:
        target_id = scene.patch.element_id
        margin = scene.patch.margin_cells
        box: tuple[int, int, int, int] | None = None
        for r in scene.rooms:
            if r.id == target_id:
                box = (
                    ox + int(round((r.x0 - margin) * p)),
                    oy + int(round((r.y0 - margin) * p)),
                    ox + int(round((r.x1 + margin) * p)),
                    oy + int(round((r.y1 + margin) * p)),
                )
                break
        if box is None:
            for d in scene.doors:
                if d.id == target_id:
                    if d.wall.orient == "h":
                        box = (
                            ox + int(round((d.wall.t0 - margin) * p)),
                            oy + int(round((d.wall.line - margin) * p)),
                            ox + int(round((d.wall.t1 + margin) * p)),
                            oy + int(round((d.wall.line + margin) * p)),
                        )
                    else:
                        box = (
                            ox + int(round((d.wall.line - margin) * p)),
                            oy + int(round((d.wall.t0 - margin) * p)),
                            ox + int(round((d.wall.line + margin) * p)),
                            oy + int(round((d.wall.t1 + margin) * p)),
                        )
                    break
        if box is not None:
            cx0, cy0, cx1, cy1 = _clamp_box(*box)
            if cx1 > cx0 and cy1 > cy0:
                idbuf[cy0:cy1, cx0:cx1] = (CLS_PATCH, 0, 0)

    return idbuf, flags


def save_idbuf(idbuf: np.ndarray, flags: np.ndarray, out_dir: Path) -> tuple[Path, Path, str]:
    """Save the ID-buffer and its flags under a digest of both PNGs."""
    import io

    buf = io.BytesIO()
    Image.fromarray(idbuf, mode="RGB").save(buf, format="PNG", compress_level=6)
    raw = buf.getvalue()
    flag_buffer = io.BytesIO()
    Image.fromarray(flags, mode="L").save(flag_buffer, format="PNG", compress_level=6)
    raw_flags = flag_buffer.getvalue()
    sha = sha256_bytes(bytes.fromhex(sha256_bytes(raw)) + raw_flags)
    sub = ensure_dir(out_dir / "idbuf" / sha[:2])
    id_path = sub / f"{sha}.png"
    fl_path = sub / f"{sha}_flags.png"
    id_path.write_bytes(raw)
    fl_path.write_bytes(raw_flags)
    return id_path, fl_path, sha
