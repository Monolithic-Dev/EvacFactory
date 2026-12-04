"""GaugePlugin registration implementing core.plugin.Plugin."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel

from evacfactory.core.plugin import REGISTRY, Oracle2, RenderResult
from evacfactory.core.schemas import Edit, Gold, Question, Variant
from evacfactory.families.gauge.knobs import GaugeKnobs
from evacfactory.families.gauge.oracle import oracle1 as _oracle1
from evacfactory.families.gauge.questions import GAUGE_SKILL_OBJS
from evacfactory.families.gauge.render import render as _render
from evacfactory.families.gauge.scene import sample_scene as _sample_scene
from evacfactory.families.gauge.schemas import GaugeScene
from evacfactory.verify.oracle2.gauge import GaugeOracle2


def _apply_gauge_edit(scene: GaugeScene, edit: Edit) -> GaugeScene:
    out = scene.model_copy(deep=True)
    out.parent_scene_id = scene.scene_id
    out.edit = edit
    if edit.type == "toggle_value":
        out.variant = Variant.FLIP
        for d in out.dials:
            if d.id == edit.target_id:
                span = d.max - d.min
                if d.red_lo <= d.value <= d.red_hi:
                    d.value = round(d.min + 0.15 * span, 3)
                else:
                    d.value = round(0.5 * (d.red_lo + d.red_hi), 3)
                break
    elif edit.type == "shuffle_clutter":
        out.variant = Variant.DIST
        out.clutter_seed = (out.clutter_seed + 17) % 100000
    return out


class GaugePlugin:
    family = "gauge"
    schema_version = "1.0"

    def knobs_model(self) -> type[BaseModel]:
        return GaugeKnobs

    def sample_scene(self, base_seed: int, index: int, knobs: BaseModel) -> GaugeScene:
        k = knobs if isinstance(knobs, GaugeKnobs) else GaugeKnobs(**knobs.model_dump())
        return _sample_scene(base_seed, index, k)

    def render(self, scene: GaugeScene, out_dir: Path) -> RenderResult:  # type: ignore[override]
        return _render(scene, out_dir)

    def skills(self) -> list[Any]:
        return list(GAUGE_SKILL_OBJS)

    def edits(self) -> dict[str, Any]:
        return {
            "toggle_value": _apply_gauge_edit,
            "shuffle_clutter": _apply_gauge_edit,
        }

    def oracle1(self, scene: Any, question: Question) -> Gold:
        return _oracle1(scene, question)

    def oracle2_factory(self) -> Oracle2 | None:
        return GaugeOracle2()

    def conformance_fixtures(self) -> list[Path]:
        fixture_dir = Path("tests/golden/gauge")
        if not fixture_dir.is_dir():
            return []
        return sorted(fixture_dir.glob("*.json"))

    def supported_gates(self) -> tuple[str, ...]:
        return (
            "G01_schema",
            "G04_visibility",
            "G05_ocr",
            "G06_oracle_agree",
            "G12_determinism",
        )


REGISTRY["gauge"] = GaugePlugin
