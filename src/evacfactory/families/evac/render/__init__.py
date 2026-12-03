"""Style parameters and top-level render dispatcher."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from evacfactory.core.plugin import RenderResult
from evacfactory.core.schemas import SceneSpec, Style


@dataclass(frozen=True)
class StyleParams:
    bg_color: tuple[int, int, int] = (255, 255, 255)
    wall_color: tuple[int, int, int] = (0, 0, 0)
    corridor_color: tuple[int, int, int] = (240, 240, 240)
    text_color: tuple[int, int, int] = (0, 0, 0)
    jitter_amp_frac: float = 0.0


def render(
    scene: SceneSpec,
    out_dir: Path,
    *,
    resolution_long_side: int | None = None,
    referenced_ids: set[str] | None = None,
    content_addressed: bool = True,
) -> RenderResult:
    """Dispatch rendering based on `scene.render.style`."""
    style = scene.render.style
    if style == Style.CAD:
        from evacfactory.families.evac.render.cad import render_cad

        return render_cad(
            scene,
            out_dir,
            resolution_long_side=resolution_long_side,
            referenced_ids=referenced_ids,
            content_addressed=content_addressed,
        )
    if style == Style.BLUEPRINT:
        from evacfactory.families.evac.render.blueprint import render_blueprint

        return render_blueprint(
            scene,
            out_dir,
            resolution_long_side=resolution_long_side,
            referenced_ids=referenced_ids,
            content_addressed=content_addressed,
        )
    if style == Style.SKETCH:
        from evacfactory.families.evac.render.sketch import render_sketch

        return render_sketch(
            scene,
            out_dir,
            resolution_long_side=resolution_long_side,
            referenced_ids=referenced_ids,
            content_addressed=content_addressed,
        )
    raise NotImplementedError(f"Style {style} is not implemented for audited builds")
