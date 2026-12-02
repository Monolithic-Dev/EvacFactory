"""Build RenderMeta from SceneSpec and rendered layout boxes."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import LabelBox, RenderElement, RenderMeta, SceneSpec


def build_render_meta(
    scene: SceneSpec,
    px_per_cell: float,
    plan_origin_px: tuple[int, int],
    elements: list[RenderElement],
    label_boxes: list[LabelBox],
    clutter_boxes: list[list[int]],
    image_sha256: str,
    size_px: tuple[int, int],
    degradation: dict[str, Any] | None = None,
) -> RenderMeta:
    """Assemble RenderMeta with element bounding boxes and legend items."""
    return RenderMeta(
        scene_id=scene.scene_id,
        variant=scene.variant,
        image_sha256=image_sha256,
        width_px=size_px[0],
        height_px=size_px[1],
        px_per_cell=px_per_cell,
        plan_origin_px=[plan_origin_px[0], plan_origin_px[1]],
        elements=elements,
        label_boxes=label_boxes,
        clutter_boxes=clutter_boxes,
        legend_items=list(scene.legend_items),
        patch=scene.patch.model_dump() if scene.patch else None,
        degradation=degradation or {"level": 0, "params": {}},
        style=scene.render.style,
        render_version="1.0",
    )
