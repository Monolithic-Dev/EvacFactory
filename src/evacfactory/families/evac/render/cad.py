"""Deterministic 2x-supersampled CAD floor-plan renderer (Tier 0)."""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from evacfactory.core.constants import MIN_DOOR_GAP_PX, MIN_WALL_PX
from evacfactory.core.hashing import sha256_bytes
from evacfactory.core.io import ensure_dir
from evacfactory.core.plugin import RenderResult
from evacfactory.core.rng import make_streams
from evacfactory.core.schemas import (
    LabelBox,
    MarkerKind,
    RenderElement,
    RoomKind,
    SceneSpec,
)
from evacfactory.families.evac.render import palette as pal
from evacfactory.families.evac.render import symbols as sym
from evacfactory.families.evac.render.degrade import apply_degradation
from evacfactory.families.evac.render.meta import build_render_meta
from evacfactory.families.evac.render.patch import draw_patch

FONT_REGULAR = Path("assets/fonts/NotoSans-Regular.ttf")
FONT_BOLD = Path("assets/fonts/NotoSans-Bold.ttf")


class RenderTooDense(Exception):
    """Raised when the scene cannot meet minimum stroke, door gap, or label height."""


@dataclass(frozen=True)
class PxLayout:
    width_px: int
    height_px: int
    px_per_cell: int
    origin_x: int
    origin_y: int
    legend_y0: int
    wall_px_1x: int
    label_px_1x: int


def _load_font(size_px: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = FONT_BOLD if bold else FONT_REGULAR
    if path.exists():
        return ImageFont.truetype(str(path), max(8, size_px))
    return ImageFont.load_default()


def compute_layout_px(scene: SceneSpec, resolution_long_side: int | None = None) -> PxLayout:
    """Compute pixel canvas dimensions and verify 1024-normalised legibility minimums."""
    res = resolution_long_side or scene.render.resolution_long_side
    w_cells, h_cells = scene.grid.width, scene.grid.height
    margin = max(16, int(round(0.03 * res)))
    legend_h = max(84, int(round(0.12 * res)))

    if w_cells >= h_cells:
        width_px = res
        usable_w = width_px - 2 * margin
        px_per_cell = usable_w // w_cells
        plan_h = px_per_cell * h_cells
        height_px = min(res, plan_h + 2 * margin + legend_h)
        if height_px < plan_h + 2 * margin + legend_h:
            usable_h = res - 2 * margin - legend_h
            px_per_cell = min(px_per_cell, usable_h // h_cells)
            height_px = px_per_cell * h_cells + 2 * margin + legend_h
    else:
        height_px = res
        usable_h = height_px - 2 * margin - legend_h
        px_per_cell = usable_h // h_cells
        width_px = px_per_cell * w_cells + 2 * margin

    if px_per_cell <= 0:
        raise RenderTooDense("px_per_cell <= 0")

    scale = 1024.0 / float(max(width_px, height_px))
    wall_px_1x = max(MIN_WALL_PX, round(0.30 * px_per_cell))
    label_px_1x = max(12, min(18, round(1.5 * px_per_cell)))

    wall_1024 = wall_px_1x * scale
    door_gap_1024 = (2.0 * px_per_cell) * scale
    label_1024 = label_px_1x * scale

    if wall_1024 < MIN_WALL_PX - 1e-6:
        raise RenderTooDense(f"wall_1024={wall_1024:.2f} < {MIN_WALL_PX}")
    if door_gap_1024 < MIN_DOOR_GAP_PX - 1e-6:
        raise RenderTooDense(f"door_gap_1024={door_gap_1024:.2f} < {MIN_DOOR_GAP_PX}")
    if label_1024 < 12.0 - 1e-6:
        raise RenderTooDense(f"label_1024={label_1024:.2f} < 12")

    plan_w = px_per_cell * w_cells
    origin_x = (width_px - plan_w) // 2
    origin_y = margin
    legend_y0 = origin_y + px_per_cell * h_cells + margin // 2

    return PxLayout(
        width_px=width_px,
        height_px=height_px,
        px_per_cell=px_per_cell,
        origin_x=origin_x,
        origin_y=origin_y,
        legend_y0=legend_y0,
        wall_px_1x=wall_px_1x,
        label_px_1x=label_px_1x,
    )


def _boxes_overlap(a: list[int], b: list[int], pad: int = 2) -> bool:
    return not (
        a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1]
    )


def place_labels(
    scene: SceneSpec,
    layout: PxLayout,
    referenced_ids: set[str] | None = None,
) -> list[LabelBox]:
    """Compute room label boxes in 1x canvas coordinates."""
    ref = referenced_ids or set()
    p = layout.px_per_cell
    ox, oy = layout.origin_x, layout.origin_y
    font = _load_font(layout.label_px_1x, bold=False)
    dummy = ImageDraw.Draw(Image.new("RGB", (10, 10)))

    boxes: list[LabelBox] = []
    for r in sorted(scene.rooms, key=lambda x: x.id):
        if scene.knobs.label_density == 0 and r.id not in ref:
            continue
        cx = ox + int(round(((r.x0 + r.x1) / 2.0) * p))
        cy = oy + int(round(((r.y0 + r.y1) / 2.0) * p))
        bbox = dummy.textbbox((cx, cy), r.label, font=font, anchor="mm")
        x0, y0, x1, y1 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
        # Clamp inside room interior
        rx0, ry0 = ox + r.x0 * p + 2, oy + r.y0 * p + 2
        rx1, ry1 = ox + r.x1 * p - 2, oy + r.y1 * p - 2
        if (x1 - x0) <= (rx1 - rx0) and (y1 - y0) <= (ry1 - ry0):
            boxes.append(LabelBox(element_id=r.id, text=r.label, bbox_px=[x0, y0, x1, y1]))
        elif r.id in ref:
            # Always draw referenced rooms even if tight
            boxes.append(LabelBox(element_id=r.id, text=r.label, bbox_px=[x0, y0, x1, y1]))
    return boxes


def place_clutter(
    scene: SceneSpec,
    layout: PxLayout,
    label_boxes: list[LabelBox],
    rng: Any,
) -> list[list[int]]:
    """Place non-overlapping furniture clutter boxes inside plain rooms (1x coords)."""
    level = scene.knobs.clutter
    if level <= 0:
        return []
    density_div = {1: 60.0, 2: 35.0, 3: 20.0}[level]
    p = layout.px_per_cell
    ox, oy = layout.origin_x, layout.origin_y

    # Collect exclusion zones: labels, markers, door buffers
    exclusions: list[list[int]] = [list(lb.bbox_px) for lb in label_boxes]
    for m in scene.markers:
        mx = ox + int(round(m.x * p))
        my = oy + int(round(m.y * p))
        exclusions.append([mx - p, my - p, mx + p, my + p])
    for d in scene.doors:
        if d.wall.orient == "h":
            dx0 = ox + d.wall.t0 * p
            dx1 = ox + d.wall.t1 * p
            dy = oy + d.wall.line * p
            exclusions.append([dx0 - p, dy - 2 * p, dx1 + p, dy + 2 * p])
        else:
            dx = ox + d.wall.line * p
            dy0 = oy + d.wall.t0 * p
            dy1 = oy + d.wall.t1 * p
            exclusions.append([dx - 2 * p, dy0 - p, dx + 2 * p, dy1 + p])

    clutter: list[list[int]] = []
    for r in sorted(scene.rooms, key=lambda x: x.id):
        if r.kind != RoomKind.ROOM or r.hazard is not None:
            continue
        area_cells = (r.x1 - r.x0) * (r.y1 - r.y0)
        target = int(area_cells / density_div)
        if target <= 0:
            continue
        rx0, ry0 = ox + r.x0 * p + layout.wall_px_1x + 4, oy + r.y0 * p + layout.wall_px_1x + 4
        rx1, ry1 = ox + r.x1 * p - layout.wall_px_1x - 4, oy + r.y1 * p - layout.wall_px_1x - 4
        if rx1 - rx0 < p * 2 or ry1 - ry0 < p * 2:
            continue

        placed_in_room = 0
        for _ in range(target * 30):
            if placed_in_room >= target:
                break
            gw = int(rng.integers(max(6, p), max(8, 2 * p)))
            gh = int(rng.integers(max(6, p), max(8, 2 * p)))
            if rx1 - gw <= rx0 or ry1 - gh <= ry0:
                continue
            gx0 = int(rng.integers(rx0, rx1 - gw))
            gy0 = int(rng.integers(ry0, ry1 - gh))
            cand = [gx0, gy0, gx0 + gw, gy0 + gh]
            if any(_boxes_overlap(cand, ex, pad=4) for ex in exclusions) or any(
                _boxes_overlap(cand, cl, pad=4) for cl in clutter
            ):
                continue
            clutter.append(cand)
            placed_in_room += 1
    return clutter


def _door_bbox_1x(d: Any, layout: PxLayout) -> list[int]:
    p = layout.px_per_cell
    ox, oy = layout.origin_x, layout.origin_y
    half_w = max(2, layout.wall_px_1x // 2)
    if d.wall.orient == "h":
        x0 = ox + d.wall.t0 * p
        x1 = ox + d.wall.t1 * p
        y = oy + d.wall.line * p
        return [x0, y - half_w, x1, y + half_w]
    else:
        x = ox + d.wall.line * p
        y0 = oy + d.wall.t0 * p
        y1 = oy + d.wall.t1 * p
        return [x - half_w, y0, x + half_w, y1]


def _draw_legend(
    draw: ImageDraw.ImageDraw,
    scene: SceneSpec,
    layout: PxLayout,
    font_2x: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> None:
    y0 = layout.legend_y0 * 2
    w2 = layout.width_px * 2
    h2 = layout.height_px * 2
    draw.rectangle([0, y0, w2, h2], fill=pal.LEGEND_BG)
    draw.line([0, y0, w2, y0], fill=pal.LEGEND_BORDER, width=2)

    x_cursor = layout.origin_x * 2
    row_y = y0 + 28
    max_x = w2 - 260

    legend_text = {
        "open_door": "Door",
        "blocked_door": "Blocked",
        "exit": "Exit",
        "exit_steps": "Steps",
        "exit_ramp": "Ramp",
        "fire": "Fire",
        "you_are_here": "You are here",
        "stairs": "Stairs",
        "lift": "Lift",
        "extinguisher": "FE",
        "assembly_point": "AP",
    }

    for item in scene.legend_items:
        if item in ("scale_bar", "north_arrow"):
            continue
        if x_cursor > max_x:
            x_cursor = layout.origin_x * 2
            row_y += 42
        if item == "open_door":
            draw.line([x_cursor, row_y, x_cursor + 24, row_y], fill=pal.BLACK, width=4)
        elif item == "blocked_door":
            sym.draw_blocked_door(draw, x_cursor, row_y - 6, x_cursor + 24, row_y + 6, stroke_w=2)
        elif item == "exit":
            draw.rectangle([x_cursor, row_y - 8, x_cursor + 24, row_y + 8], fill=pal.EXIT_GREEN)
        elif item == "exit_steps":
            sym.draw_exit_steps(draw, x_cursor + 12, row_y, size=14)
        elif item == "exit_ramp":
            sym.draw_exit_ramp(draw, x_cursor + 12, row_y, size=14)
        elif item == "fire":
            draw.rectangle([x_cursor, row_y - 8, x_cursor + 24, row_y + 8], fill=pal.FIRE_RED)
        elif item == "you_are_here":
            sym.draw_you_are_here(draw, x_cursor + 12, row_y, rad=10)
        elif item == "stairs":
            sym.draw_stairs(draw, x_cursor, row_y - 10, x_cursor + 24, row_y + 10)
        elif item == "lift":
            sym.draw_lift(draw, x_cursor, row_y - 10, x_cursor + 24, row_y + 10)
        elif item == "extinguisher":
            sym.draw_extinguisher(draw, x_cursor + 12, row_y, font_2x, size=10)
        elif item == "assembly_point":
            sym.draw_assembly_point(draw, x_cursor + 12, row_y, font_2x, rad=10)

        lbl = legend_text.get(item, item)
        draw.text((x_cursor + 32, row_y), lbl, fill=pal.BLACK, font=font_2x, anchor="lm")
        x_cursor += 32 + max(70, len(lbl) * 14 + 28)

    if "scale_bar" in scene.legend_items:
        px_per_m_2x = (layout.px_per_cell * 2) / scene.grid.cell_m
        sym.draw_scale_bar(draw, w2 - 240, y0 + 24, px_per_m_2x, font_2x)
    if "north_arrow" in scene.legend_items:
        sym.draw_north_arrow(draw, w2 - 60, y0 + 52, scene.north_deg, font_2x, rad=18)


def render_cad(
    scene: SceneSpec,
    out_dir: Path,
    *,
    resolution_long_side: int | None = None,
    referenced_ids: set[str] | None = None,
    content_addressed: bool = True,
) -> RenderResult:
    """Render `scene` in CAD style at 2x supersampling and downscale to target resolution."""
    layout = compute_layout_px(scene, resolution_long_side=resolution_long_side)
    streams = make_streams(scene.seed)

    label_boxes = place_labels(scene, layout, referenced_ids=referenced_ids)
    clutter_boxes = place_clutter(scene, layout, label_boxes, streams.render)

    w2, h2 = layout.width_px * 2, layout.height_px * 2
    p2 = layout.px_per_cell * 2
    ox2, oy2 = layout.origin_x * 2, layout.origin_y * 2
    wall2 = layout.wall_px_1x * 2

    img = Image.new("RGB", (w2, h2), pal.WHITE)
    draw = ImageDraw.Draw(img)
    font_2x = _load_font(layout.label_px_1x * 2, bold=False)
    font_bold_2x = _load_font(layout.label_px_1x * 2, bold=True)

    # 1. Room fills & special room patterns
    elements: list[RenderElement] = []
    for r in sorted(scene.rooms, key=lambda x: x.id):
        rx0, ry0 = ox2 + r.x0 * p2, oy2 + r.y0 * p2
        rx1, ry1 = ox2 + r.x1 * p2, oy2 + r.y1 * p2
        fill = pal.CORRIDOR_GREY if r.kind == RoomKind.CORRIDOR else pal.WHITE
        draw.rectangle([rx0, ry0, rx1, ry1], fill=fill)
        if r.hazard == "fire":
            sym.draw_fire_room(draw, rx0, ry0, rx1, ry1)
        elif r.kind == RoomKind.STAIR:
            sym.draw_stairs(draw, rx0, ry0, rx1, ry1)
        elif r.kind == RoomKind.LIFT:
            sym.draw_lift(draw, rx0, ry0, rx1, ry1)

        elements.append(
            RenderElement(
                id=r.id,
                kind="room",
                bbox_px=[
                    layout.origin_x + r.x0 * layout.px_per_cell,
                    layout.origin_y + r.y0 * layout.px_per_cell,
                    layout.origin_x + r.x1 * layout.px_per_cell,
                    layout.origin_y + r.y1 * layout.px_per_cell,
                ],
            )
        )

    # 2. Clutter glyphs
    for cb in clutter_boxes:
        draw.rectangle(
            [cb[0] * 2, cb[1] * 2, cb[2] * 2, cb[3] * 2],
            fill=pal.CLUTTER_GREY,
            outline=pal.CLUTTER_OUTLINE,
            width=2,
        )

    # 3. Room walls (perimeter of each room; corridor-corridor walls skipped if opening)
    for r in scene.rooms:
        rx0, ry0 = ox2 + r.x0 * p2, oy2 + r.y0 * p2
        rx1, ry1 = ox2 + r.x1 * p2, oy2 + r.y1 * p2
        draw.rectangle([rx0, ry0, rx1, ry1], outline=pal.BLACK, width=wall2)

    # 4. Doors & Exits
    gw_px, gh_px = scene.grid.width, scene.grid.height
    for d in sorted(scene.doors, key=lambda x: x.id):
        b1x = _door_bbox_1x(d, layout)
        dx0, dy0, dx1, dy1 = b1x[0] * 2, b1x[1] * 2, b1x[2] * 2, b1x[3] * 2
        if d.b == "OUT":
            if d.wall.orient == "h":
                out_dx, out_dy = 0, (-1 if d.wall.line == 0 else 1)
            else:
                out_dx, out_dy = (-1 if d.wall.line == 0 else 1), 0
            sym.draw_exit(
                draw,
                dx0,
                dy0,
                dx1,
                dy1,
                d.exit_label or "?",
                out_dx,
                out_dy,
                font_bold_2x,
                blocked=d.blocked,
            )
            # Step/ramp indicator next to exit
            cx, cy = (dx0 + dx1) // 2, (dy0 + dy1) // 2
            sx = cx + out_dx * 22 + (18 if out_dx == 0 else 0)
            sy = cy + out_dy * 22 + (18 if out_dy == 0 else 0)
            if d.step_free:
                sym.draw_exit_ramp(draw, sx, sy, size=12)
            else:
                sym.draw_exit_steps(draw, sx, sy, size=12)
        elif d.blocked:
            sym.draw_blocked_door(draw, dx0, dy0, dx1, dy1, stroke_w=max(3, wall2 // 2))
        else:
            sym.draw_open_door(draw, dx0, dy0, dx1, dy1, d.wall.orient, d.swing, wall2)

        elements.append(RenderElement(id=d.id, kind="door", bbox_px=b1x))

    # 5. Labels
    for lb in label_boxes:
        cx = lb.bbox_px[0] + lb.bbox_px[2]
        cy = lb.bbox_px[1] + lb.bbox_px[3]
        draw.text((cx, cy), lb.text, fill=pal.BLACK, font=font_2x, anchor="mm")

    # 6. Markers
    for m in sorted(scene.markers, key=lambda x: x.id):
        mx1 = layout.origin_x + int(round(m.x * layout.px_per_cell))
        my1 = layout.origin_y + int(round(m.y * layout.px_per_cell))
        mx2, my2 = mx1 * 2, my1 * 2
        if m.kind == MarkerKind.YOU_ARE_HERE:
            sym.draw_you_are_here(draw, mx2, my2, rad=max(12, p2 // 2))
        elif m.kind == MarkerKind.EXTINGUISHER:
            sym.draw_extinguisher(draw, mx2, my2, font_bold_2x, size=max(10, p2 // 2))
        elif m.kind == MarkerKind.ASSEMBLY_POINT:
            sym.draw_assembly_point(draw, mx2, my2, font_bold_2x, rad=max(10, p2 // 2))
        rad1 = max(6, layout.px_per_cell // 2)
        elements.append(
            RenderElement(
                id=m.id,
                kind="marker",
                bbox_px=[mx1 - rad1, my1 - rad1, mx1 + rad1, my1 + rad1],
            )
        )

    # 7. Legend strip
    _draw_legend(draw, scene, layout, font_2x)

    # Downscale 2x -> 1x with Lanczos and apply degradation (level 0 = identity)
    final_img = img.resize((layout.width_px, layout.height_px), Image.Resampling.LANCZOS)
    final_img = apply_degradation(final_img, scene.render.degradation, streams.render)
    if scene.patch is not None:
        el_map = {el.id: el for el in elements}
        target_el = el_map.get(scene.patch.element_id)
        if target_el is not None:
            margin_px = scene.patch.margin_cells * layout.px_per_cell
            final_img = draw_patch(final_img, tuple(target_el.bbox_px), margin_px=margin_px)

    buf = io.BytesIO()
    final_img.save(buf, format="PNG", compress_level=6, pnginfo=None)
    png_bytes = buf.getvalue()
    img_sha = sha256_bytes(png_bytes)

    if content_addressed:
        img_path = out_dir / "images" / img_sha[:2] / f"{img_sha}.png"
    else:
        img_path = out_dir / f"{scene.scene_id}.png"
    ensure_dir(img_path.parent)
    img_path.write_bytes(png_bytes)

    meta = build_render_meta(
        scene=scene,
        px_per_cell=float(layout.px_per_cell),
        plan_origin_px=(layout.origin_x, layout.origin_y),
        elements=elements,
        label_boxes=label_boxes,
        clutter_boxes=clutter_boxes,
        image_sha256=img_sha,
        size_px=(layout.width_px, layout.height_px),
    )

    _ = (gw_px, gh_px)
    return RenderResult(image_path=img_path, image_sha256=img_sha, render_meta=meta)
