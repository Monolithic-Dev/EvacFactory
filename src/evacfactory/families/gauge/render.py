"""2x-supersampled Pillow renderer for GaugeScene dial panels."""

from __future__ import annotations

import io
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from evacfactory.core.hashing import sha256_bytes
from evacfactory.core.io import ensure_dir
from evacfactory.core.plugin import RenderResult
from evacfactory.core.schemas import LabelBox, RenderElement, RenderMeta
from evacfactory.families.gauge.schemas import Dial, GaugeScene

FONT_REGULAR = Path("assets/fonts/NotoSans-Regular.ttf")
FONT_BOLD = Path("assets/fonts/NotoSans-Bold.ttf")

# 270-degree sweep starting at 135 deg (bottom-left) clockwise to 45 deg (bottom-right) in screen coords
SWEEP_START_DEG = 135.0
SWEEP_SPAN_DEG = 270.0


def value_to_angle_deg(val: float, vmin: float, vmax: float) -> float:
    """Map a dial reading to screen-clockwise angle in degrees (135 = min, 405 = max)."""
    span = max(1e-9, vmax - vmin)
    frac = max(0.0, min(1.0, (val - vmin) / span))
    return SWEEP_START_DEG + frac * SWEEP_SPAN_DEG


def _load_font(path: Path, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if path.is_file():
        return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def render(
    scene: GaugeScene,
    out_dir: Path,
    *,
    content_addressed: bool = True,
) -> RenderResult:
    """Render `GaugeScene` at 2x supersampling and downscale with Lanczos."""
    n = max(1, len(scene.dials))
    cols = math.ceil(math.sqrt(n))
    rows = math.ceil(n / cols)
    long_side = int(scene.resolution_long_side)
    w1 = long_side
    h1 = max(512, int(round(long_side * (rows / cols))))
    if h1 > long_side:
        h1 = long_side
        w1 = max(512, int(round(long_side * (cols / rows))))

    w2, h2 = w1 * 2, h1 * 2
    img = Image.new("RGB", (w2, h2), (248, 250, 252))
    draw = ImageDraw.Draw(img)

    font_tick = _load_font(FONT_REGULAR, 26)  # >= 13px at 1x
    font_title = _load_font(FONT_BOLD, 30)

    cell_w = w2 // cols
    cell_h = h2 // rows
    elements: list[RenderElement] = []
    label_boxes: list[LabelBox] = []
    clutter_boxes: list[list[int]] = []

    for idx, dial in enumerate(scene.dials):
        r_idx = idx // cols
        c_idx = idx % cols
        cx = c_idx * cell_w + cell_w // 2
        cy = r_idx * cell_h + cell_h // 2
        rad = int(min(cell_w, cell_h) * 0.36)

        # Outer dial circle
        bbox2 = [cx - rad, cy - rad, cx + rad, cy + rad]
        draw.ellipse(bbox2, fill=(255, 255, 255), outline=(30, 41, 59), width=6)

        # Red zone arc
        a_lo = value_to_angle_deg(dial.red_lo, dial.min, dial.max)
        a_hi = value_to_angle_deg(dial.red_hi, dial.min, dial.max)
        arc_r = rad - 16
        draw.arc(
            [cx - arc_r, cy - arc_r, cx + arc_r, cy + arc_r],
            start=a_lo,
            end=a_hi,
            fill=(220, 38, 38),
            width=18,
        )

        # Ticks & numeric labels
        cur = dial.min
        while cur <= dial.max + 1e-6:
            ang_rad = math.radians(value_to_angle_deg(cur, dial.min, dial.max))
            tx0 = cx + math.cos(ang_rad) * (rad - 24)
            ty0 = cy + math.sin(ang_rad) * (rad - 24)
            tx1 = cx + math.cos(ang_rad) * (rad - 6)
            ty1 = cy + math.sin(ang_rad) * (rad - 6)
            draw.line([(tx0, ty0), (tx1, ty1)], fill=(15, 23, 42), width=4)

            lx = cx + math.cos(ang_rad) * (rad - 54)
            ly = cy + math.sin(ang_rad) * (rad - 54)
            txt = f"{int(cur) if abs(cur - round(cur)) < 1e-6 else round(cur, 1)}"
            draw.text((lx, ly), txt, fill=(15, 23, 42), font=font_tick, anchor="mm")
            tb = draw.textbbox((lx, ly), txt, font=font_tick, anchor="mm")
            label_boxes.append(
                LabelBox(
                    element_id=dial.id,
                    text=txt,
                    bbox_px=[
                        int(tb[0] // 2),
                        int(tb[1] // 2),
                        int((tb[2] + 1) // 2),
                        int((tb[3] + 1) // 2),
                    ],
                )
            )
            cur += dial.tick

        # Needle
        n_ang = math.radians(value_to_angle_deg(dial.value, dial.min, dial.max))
        needle_radius = rad - 90
        nx = cx + math.cos(n_ang) * needle_radius
        ny = cy + math.sin(n_ang) * needle_radius
        draw.line([(cx, cy), (nx, ny)], fill=(185, 28, 28), width=8)
        draw.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(15, 23, 42))

        # Dial label at bottom center
        title_txt = f"{dial.label} ({dial.unit})"
        ty = cy + rad + int(cell_h * 0.055)
        draw.text((cx, ty), title_txt, fill=(15, 23, 42), font=font_title, anchor="mm")
        tb_t = draw.textbbox((cx, ty), title_txt, font=font_title, anchor="mm")
        label_boxes.append(
            LabelBox(
                element_id=dial.id,
                text=title_txt,
                bbox_px=[
                    int(tb_t[0] // 2),
                    int(tb_t[1] // 2),
                    int((tb_t[2] + 1) // 2),
                    int((tb_t[3] + 1) // 2),
                ],
            )
        )

        elements.append(
            RenderElement(
                id=dial.id,
                kind="dial",
                bbox_px=[bbox2[0] // 2, bbox2[1] // 2, bbox2[2] // 2, bbox2[3] // 2],
            )
        )
        elements.append(
            RenderElement(
                id=f"{dial.id}_needle",
                kind="needle",
                bbox_px=[
                    int(min(cx, nx) // 2) - 4,
                    int(min(cy, ny) // 2) - 4,
                    int(max(cx, nx) // 2) + 4,
                    int(max(cy, ny) // 2) + 4,
                ],
            )
        )

    final_img = img.resize((w1, h1), Image.Resampling.LANCZOS)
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

    meta = RenderMeta(
        scene_id=scene.scene_id,
        width_px=w1,
        height_px=h1,
        px_per_cell=1.0,
        plan_origin_px=[0, 0],
        elements=elements,
        label_boxes=label_boxes,
        clutter_boxes=clutter_boxes,
        image_sha256=img_sha,
    )
    meta_path = ensure_dir(out_dir / "render_meta") / f"{scene.scene_id}.json"
    meta_path.write_text(meta.model_dump_json(indent=2), encoding="utf-8")

    _ = Dial
    return RenderResult(image_path=img_path, image_sha256=img_sha, render_meta=meta)
