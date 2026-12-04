"""Step 2: Define family SceneSpecBase subclass and deterministic `sample_scene`."""

from __future__ import annotations

from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import RenderConfig, SceneSpecBase
from evacfactory.families._template.knobs import TemplateKnobs


class TemplateScene(SceneSpecBase):
    family: str = "template"


def sample_scene(base_seed: int, index: int, knobs: TemplateKnobs | None = None) -> TemplateScene:
    k = knobs or TemplateKnobs()
    s = scene_seed(base_seed, index)
    _streams = make_streams(s)
    return TemplateScene(
        scene_id=f"tpl-s{base_seed:04d}-n{index:04d}",
        seed=s,
        base_seed=base_seed,
        index=index,
        knobs=k,
        render=RenderConfig(),
    )
