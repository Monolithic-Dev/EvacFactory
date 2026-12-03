"""Vector symbol drawing functions in 2x supersampled pixel space."""

from __future__ import annotations

import math

from PIL import ImageDraw, ImageFont

from evacfactory.families.evac.render import palette as pal


def draw_open_door(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    orient: str,
    swing: str,
    wall_px: int,
) -> None:
    """Clear wall gap and draw thin swing arc (if swing != 'none')."""
    draw.rectangle([x0, y0, x1, y1], fill=pal.WHITE)
    if swing == "none":
        return
    span = max(x1 - x0, y1 - y0)
    r = max(6, span)
    if orient == "h":
        hinge_x, hinge_y = x0, (y0 + y1) // 2
        if swing == "a_side":
            draw.line(
                [hinge_x, hinge_y, hinge_x, hinge_y - r],
                fill=pal.SWING_ARC_GREY,
                width=max(1, wall_px // 3),
            )
            draw.arc(
                [hinge_x - r, hinge_y - r, hinge_x + r, hinge_y + r],
                start=270,
                end=360,
                fill=pal.SWING_ARC_GREY,
                width=max(1, wall_px // 3),
            )
        else:
            draw.line(
                [hinge_x, hinge_y, hinge_x, hinge_y + r],
                fill=pal.SWING_ARC_GREY,
                width=max(1, wall_px // 3),
            )
            draw.arc(
                [hinge_x - r, hinge_y - r, hinge_x + r, hinge_y + r],
                start=0,
                end=90,
                fill=pal.SWING_ARC_GREY,
                width=max(1, wall_px // 3),
            )
    else:
        hinge_x, hinge_y = (x0 + x1) // 2, y0
        if swing == "a_side":
            draw.line(
                [hinge_x, hinge_y, hinge_x - r, hinge_y],
                fill=pal.SWING_ARC_GREY,
                width=max(1, wall_px // 3),
            )
            draw.arc(
                [hinge_x - r, hinge_y - r, hinge_x + r, hinge_y + r],
                start=90,
                end=180,
                fill=pal.SWING_ARC_GREY,
                width=max(1, wall_px // 3),
            )
        else:
            draw.line(
                [hinge_x, hinge_y, hinge_x + r, hinge_y],
                fill=pal.SWING_ARC_GREY,
                width=max(1, wall_px // 3),
            )
            draw.arc(
                [hinge_x - r, hinge_y - r, hinge_x + r, hinge_y + r],
                start=0,
                end=90,
                fill=pal.SWING_ARC_GREY,
                width=max(1, wall_px // 3),
            )


def draw_blocked_door(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    stroke_w: int = 3,
) -> None:
    """Draw red bar with white X (two crossed strokes, never a font glyph)."""
    draw.rectangle([x0, y0, x1, y1], fill=pal.BLOCKED_RED)
    pad = max(2, min(x1 - x0, y1 - y0) // 5)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    half = max(4, min((x1 - x0) // 2, (y1 - y0) // 2, 12) - pad // 2)
    draw.line([cx - half, cy - half, cx + half, cy + half], fill=pal.WHITE, width=stroke_w)
    draw.line([cx - half, cy + half, cx + half, cy - half], fill=pal.WHITE, width=stroke_w)


def draw_exit(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    label: str,
    out_dx: int,
    out_dy: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    blocked: bool = False,
) -> None:
    """Draw green exit block (or blocked red bar), circled letter, and outward arrow."""
    if blocked:
        draw_blocked_door(draw, x0, y0, x1, y1, stroke_w=3)
    else:
        draw.rectangle([x0, y0, x1, y1], fill=pal.EXIT_GREEN)

    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    offset = max(18, int(min(x1 - x0, y1 - y0) * 1.1))
    bx = cx + out_dx * offset
    by = cy + out_dy * offset
    rad = max(12, offset // 2)
    col = pal.BLOCKED_RED if blocked else pal.EXIT_GREEN
    draw.ellipse([bx - rad, by - rad, bx + rad, by + rad], fill=col, outline=pal.BLACK, width=2)
    draw.text((bx, by), label, fill=pal.WHITE, font=font, anchor="mm")

    # Outward arrow
    ax0, ay0 = bx + out_dx * (rad + 2), by + out_dy * (rad + 2)
    ax1, ay1 = ax0 + out_dx * 10, ay0 + out_dy * 10
    draw.line([ax0, ay0, ax1, ay1], fill=col, width=3)


def draw_exit_steps(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int = 12) -> None:
    """Draw three short stacked bars representing Steps."""
    for i in range(3):
        y = cy - size // 2 + i * (size // 3 + 2)
        w = size - i * 3
        draw.rectangle([cx - w // 2, y, cx + w // 2, y + 3], fill=pal.BLACK)


def draw_exit_ramp(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int = 12) -> None:
    """Draw wedge triangle representing Ramp/step-free."""
    pts = [
        (cx - size // 2, cy + size // 2),
        (cx + size // 2, cy + size // 2),
        (cx + size // 2, cy - size // 2),
    ]
    draw.polygon(pts, fill=pal.EXIT_GREEN, outline=pal.BLACK)


def draw_fire_room(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int) -> None:
    """Draw light red fill + diagonal hatch + flame polygon."""
    draw.rectangle([x0, y0, x1, y1], fill=pal.FIRE_FILL)
    step = 16
    w, h = x1 - x0, y1 - y0
    for d in range(-h, w, step):
        p0 = (max(x0, x0 + d), max(y0, y0 - min(0, d)))
        p1 = (min(x1, x0 + d + h), min(y1, y0 + h - max(0, (x0 + d + h) - x1)))
        if p0[0] < x1 and p1[0] > x0:
            draw.line([p0, p1], fill=pal.FIRE_RED, width=2)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    s = max(10, min(w, h) // 6)
    flame = [
        (cx, cy - s),
        (cx + s // 2, cy),
        (cx + s // 3, cy + s),
        (cx - s // 3, cy + s),
        (cx - s // 2, cy),
    ]
    draw.polygon(flame, fill=pal.FIRE_RED, outline=pal.BLACK)


def draw_you_are_here(draw: ImageDraw.ImageDraw, cx: int, cy: int, rad: int = 12) -> None:
    """Blue filled circle with white crosshair."""
    draw.ellipse(
        [cx - rad, cy - rad, cx + rad, cy + rad], fill=pal.START_BLUE, outline=pal.BLACK, width=2
    )
    draw.line([cx - rad - 3, cy, cx + rad + 3, cy], fill=pal.WHITE, width=2)
    draw.line([cx, cy - rad - 3, cx, cy + rad + 3], fill=pal.WHITE, width=2)


def draw_stairs(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int) -> None:
    """Parallel tread lines inside stair room."""
    step = max(8, (y1 - y0) // 8)
    for y in range(y0 + step, y1 - 2, step):
        draw.line([x0 + 4, y, x1 - 4, y], fill=pal.SWING_ARC_GREY, width=2)


def draw_lift(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int) -> None:
    """Square with crossed diagonals."""
    draw.rectangle([x0 + 4, y0 + 4, x1 - 4, y1 - 4], outline=pal.BLACK, width=2)
    draw.line([x0 + 4, y0 + 4, x1 - 4, y1 - 4], fill=pal.BLACK, width=2)
    draw.line([x0 + 4, y1 - 4, x1 - 4, y0 + 4], fill=pal.BLACK, width=2)


def draw_extinguisher(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    size: int = 12,
) -> None:
    draw.rectangle(
        [cx - size, cy - size, cx + size, cy + size],
        fill=pal.EXTINGUISHER_RED,
        outline=pal.BLACK,
        width=2,
    )
    draw.text((cx, cy), "FE", fill=pal.WHITE, font=font, anchor="mm")


def draw_assembly_point(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    rad: int = 12,
) -> None:
    draw.ellipse(
        [cx - rad, cy - rad, cx + rad, cy + rad],
        fill=pal.ASSEMBLY_GREEN,
        outline=pal.BLACK,
        width=2,
    )
    draw.text((cx, cy), "AP", fill=pal.WHITE, font=font, anchor="mm")


def draw_scale_bar(
    draw: ImageDraw.ImageDraw,
    x0: int,
    y0: int,
    px_per_m: float,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
) -> None:
    """Draw scale bar with ticks at 0, 5, 10 m."""
    bar_w = max(20, int(round(10.0 * px_per_m)))
    mid_w = bar_w // 2
    draw.rectangle([x0, y0, x0 + mid_w, y0 + 8], fill=pal.BLACK, outline=pal.BLACK)
    draw.rectangle([x0 + mid_w, y0, x0 + bar_w, y0 + 8], fill=pal.WHITE, outline=pal.BLACK)
    draw.text((x0, y0 + 14), "0", fill=pal.BLACK, font=font, anchor="mt")
    draw.text((x0 + mid_w, y0 + 14), "5", fill=pal.BLACK, font=font, anchor="mt")
    draw.text((x0 + bar_w, y0 + 14), "10 m", fill=pal.BLACK, font=font, anchor="mt")


def draw_north_arrow(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    angle_deg: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    rad: int = 18,
) -> None:
    """Draw north arrow rotated clockwise from image-up by `angle_deg`."""
    theta = math.radians(angle_deg)
    dx = math.sin(theta)
    dy = -math.cos(theta)
    tip = (cx + dx * rad, cy + dy * rad)
    tail = (cx - dx * rad * 0.6, cy - dy * rad * 0.6)
    draw.ellipse(
        [cx - rad - 4, cy - rad - 4, cx + rad + 4, cy + rad + 4], outline=pal.BLACK, width=2
    )
    draw.line([tail, tip], fill=pal.BLACK, width=3)
    draw.text(
        (cx + dx * (rad + 12), cy + dy * (rad + 12)), "N", fill=pal.BLACK, font=font, anchor="mm"
    )
