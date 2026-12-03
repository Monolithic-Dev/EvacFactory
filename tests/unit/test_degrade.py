"""Tests for Phase 7 degradations and blueprint/sketch renderers."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image

from evacfactory.core.schemas import Style
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.render import render
from evacfactory.families.evac.render.degrade import apply_degradation
from evacfactory.families.evac.scene import sample_scene


def test_levels_deterministic() -> None:
    base = Image.new("RGB", (128, 128), (240, 240, 240))
    arr = np.asarray(base)
    out0 = apply_degradation(base, 0, np.random.default_rng(1))
    assert np.array_equal(np.asarray(out0), arr)

    for lvl in (1, 2):
        a = np.asarray(apply_degradation(base, lvl, np.random.default_rng(99)))
        b = np.asarray(apply_degradation(base, lvl, np.random.default_rng(99)))
        assert np.array_equal(a, b)
        assert not np.array_equal(a, arr)


def test_blueprint_and_sketch_render(tmp_path: Path) -> None:
    for style in (Style.BLUEPRINT, Style.SKETCH):
        sc = sample_scene(7, 7, knobs=EvacKnobs(n_rooms=10))
        sc.render.style = style
        res = render(sc, tmp_path / style.value)
        assert res.image_path.is_file()
        img = Image.open(io.BytesIO(res.image_path.read_bytes()))
        assert img.size[0] >= 512
        assert img.size[1] >= 512
