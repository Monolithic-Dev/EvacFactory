"""Evidence & route overlay renderer (docs/phases/phase-2-generator-renderer.md #12)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from evacfactory.core.io import ensure_dir
from evacfactory.core.schemas import RenderMeta
from evacfactory.families.evac.render import palette as pal


def draw_overlay(
    image_path: Path,
    render_meta: RenderMeta,
    evidence_ids: list[str],
    out_path: Path,
    route_polyline_px: list[tuple[int, int]] | None = None,
    model_exit_id: str | None = None,
) -> Path:
    """Draw evidence boxes (orange), gold route (green), and model exit (red) over image."""
    base = Image.open(image_path).convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    elem_map = {e.id: e for e in render_meta.elements}
    for eid in evidence_ids:
        el = elem_map.get(eid)
        if el is not None:
            x0, y0, x1, y1 = el.bbox_px
            draw.rectangle(
                [x0 - 3, y0 - 3, x1 + 3, y1 + 3], outline=pal.OVERLAY_EVIDENCE_ORANGE, width=3
            )

    if route_polyline_px and len(route_polyline_px) >= 2:
        draw.line(route_polyline_px, fill=pal.OVERLAY_ROUTE_GREEN, width=4)

    if model_exit_id and model_exit_id in elem_map:
        x0, y0, x1, y1 = elem_map[model_exit_id].bbox_px
        draw.rectangle(
            [x0 - 4, y0 - 4, x1 + 4, y1 + 4], outline=pal.OVERLAY_MODEL_EXIT_RED, width=4
        )

    combined = Image.alpha_composite(base, overlay).convert("RGB")
    ensure_dir(out_path.parent)
    combined.save(out_path, format="PNG", compress_level=6, pnginfo=None)
    return out_path
