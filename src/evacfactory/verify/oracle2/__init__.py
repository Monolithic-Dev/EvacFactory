"""Oracle 2 public entry point (implements core.plugin.Oracle2)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from evacfactory.core.plugin import Oracle2
from evacfactory.core.schemas import Item, Question, RenderMeta, SceneSpec, SkillId
from evacfactory.core.version import git_short_hash
from evacfactory.verify.oracle2.extract import Structure, extract_structure
from evacfactory.verify.oracle2.idbuffer import ElementIndex, rasterize
from evacfactory.verify.oracle2.solve2 import solve as solve_px


class Oracle2Impl(Oracle2):
    """Pixel-derived Oracle 2 implementation."""

    def extract_for_scene(self, scene: SceneSpec, render_meta: RenderMeta) -> Structure:
        origin = (render_meta.plan_origin_px[0], render_meta.plan_origin_px[1])
        size = (render_meta.width_px, render_meta.height_px)
        idbuf, flags = rasterize(scene, render_meta.px_per_cell, origin, size)
        elem_idx = ElementIndex.from_scene(scene)
        return extract_structure(idbuf, flags, render_meta.px_per_cell, elem_idx)

    def solve(
        self,
        idbuf: Any,
        flags: Any,
        render_meta: RenderMeta,
        question: Question,
    ) -> Any:
        raise NotImplementedError("Use answer_for_item(item, scene, render_meta) for full context")

    def extract_from_artifacts(
        self, scene: SceneSpec, render_meta: RenderMeta, idbuf_path: Path
    ) -> Structure:
        flags_path = idbuf_path.with_name(f"{idbuf_path.stem}_flags.png")
        with Image.open(idbuf_path) as image, Image.open(flags_path) as flags_image:
            size = (render_meta.width_px, render_meta.height_px)
            if image.mode != "RGB" or flags_image.mode != "L":
                raise ValueError("Expected RGB ID-buffer and grayscale flags")
            if image.size != size or flags_image.size != size:
                raise ValueError("Pixel artifact dimensions do not match render metadata")
            return extract_structure(
                np.array(image),
                np.array(flags_image),
                render_meta.px_per_cell,
                ElementIndex.from_scene(scene),
            )

    def answer_for_item(
        self,
        item: Item,
        scene: SceneSpec,
        render_meta: RenderMeta,
        *,
        idbuf_path: Path | None = None,
    ) -> tuple[Any, str]:
        structure = (
            self.extract_from_artifacts(scene, render_meta, idbuf_path)
            if idbuf_path is not None
            else self.extract_for_item(scene, render_meta)
        )
        labels_by_room = {r.id: r.label for r in scene.rooms}
        params: dict[str, Any] = {"labels_by_room": labels_by_room}
        if item.skill_id == SkillId.SK03_DISTANCE:
            exit_match = re.search(r"\bExit\s+([A-E])\b", item.question_text, re.IGNORECASE)
            if exit_match:
                params["exit"] = exit_match[1].upper()
        ans = solve_px(
            structure,
            item.skill_id,
            item.persona,
            params=params,
        )
        return ans, git_short_hash()

    def extract_for_item(self, scene: SceneSpec, render_meta: RenderMeta) -> Structure:
        return self.extract_for_scene(scene, render_meta)
