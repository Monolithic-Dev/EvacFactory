"""Step 6: Implement Plugin and register `REGISTRY['<family>'] = <Plugin>`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel

from evacfactory.core.plugin import Oracle2, RenderResult
from evacfactory.core.schemas import Gold, Question, SceneSpecBase
from evacfactory.families._template.knobs import TemplateKnobs
from evacfactory.families._template.oracle import oracle1 as _oracle1
from evacfactory.families._template.render import render as _render
from evacfactory.families._template.scene import sample_scene as _sample_scene


class TemplatePlugin:
    family = "template"
    schema_version = "1.0"

    def knobs_model(self) -> type[BaseModel]:
        return TemplateKnobs

    def sample_scene(self, base_seed: int, index: int, knobs: BaseModel) -> SceneSpecBase:
        return _sample_scene(base_seed, index, knobs if isinstance(knobs, TemplateKnobs) else None)

    def render(self, scene: SceneSpecBase, out_dir: Path) -> RenderResult:
        return _render(scene, out_dir)

    def skills(self) -> list[Any]:
        return []

    def edits(self) -> Any:
        return {}

    def oracle1(self, scene: Any, question: Question) -> Gold:
        return _oracle1(scene, question)

    def oracle2_factory(self) -> Oracle2 | None:
        return None

    def conformance_fixtures(self) -> list[Path]:
        return []


# Uncomment to register your new family:
# from evacfactory.core.plugin import REGISTRY
# REGISTRY["template"] = TemplatePlugin
