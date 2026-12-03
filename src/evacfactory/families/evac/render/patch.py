"""Ablation patch drawing (grey #9A9A9A hatched rectangle with 'Obscured')."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_BOLD = Path("assets/fonts/NotoSans-Bold.ttf")


def draw_patch(
    img: Image.Image,
    bbox_px: tuple[int, int, int, int],
    margin_px: int = 0,
) -> Image.Image:
    """Draw a grey hatched ablation patch over `bbox_px` expanded by `margin_px`."""
    out = img.copy()
    draw = ImageDraw.Draw(out)
    w, h = out.size
    x0 = max(0, bbox_px[0] - margin_px)
    y0 = max(0, bbox_px[1] - margin_px)
    x1 = min(w, bbox_px[2] + margin_px)
    y1 = min(h, bbox_px[3] + margin_px)
    if x1 <= x0 or y1 <= y0:
        return out

    draw.rectangle([x0, y0, x1, y1], fill=(154, 154, 154), outline=(60, 60, 60), width=2)
    step = 10
    pw, ph = x1 - x0, y1 - y0
    for d in range(-ph, pw, step):
        p0 = (max(x0, x0 + d), max(y0, y0 - min(0, d)))
        p1 = (min(x1, x0 + d + ph), min(y1, y0 + ph - max(0, (x0 + d + ph) - x1)))
        if p0[0] < x1 and p1[0] > x0:
            draw.line([p0, p1], fill=(110, 110, 110), width=1)

    font = (
        ImageFont.truetype(str(FONT_BOLD), 11)
        if FONT_BOLD.exists()
        else ImageFont.load_default()
    )
    draw.text(((x0 + x1) // 2, (y0 + y1) // 2), "Obscured", fill=(25, 25, 25), font=font, anchor="mm")
    return out
