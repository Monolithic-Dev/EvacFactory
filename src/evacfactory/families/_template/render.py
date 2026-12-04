"""Step 3: Implement deterministic Pillow/SVG renderer returning RenderResult."""

from __future__ import annotations

from pathlib import Path

from evacfactory.core.plugin import RenderResult
from evacfactory.core.schemas import SceneSpecBase


def render(scene: SceneSpecBase, out_dir: Path) -> RenderResult:
    _ = (scene, out_dir)
    raise NotImplementedError("Implement render(scene, out_dir) -> RenderResult")
