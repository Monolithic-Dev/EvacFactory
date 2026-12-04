"""Plugin conformance suite parametrized over ['evac', 'gauge'] (api-spec.md §4)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import evacfactory.families  # noqa: F401
from evacfactory.core.plugin import REGISTRY, GateContext, get_plugin
from evacfactory.pipeline import build
from evacfactory.verify.gates.registry import run_item_gates


@pytest.mark.parametrize("family", ["evac", "gauge"])
def test_schema_roundtrip(family: str) -> None:
    assert family in REGISTRY
    plugin = get_plugin(family)
    knobs = plugin.knobs_model()()
    sc = plugin.sample_scene(7, 1, knobs)
    raw = sc.model_dump_json()
    reloaded = type(sc).model_validate_json(raw)
    assert reloaded.scene_id == sc.scene_id


@pytest.mark.parametrize("family", ["evac", "gauge"])
def test_sample_scene_deterministic(family: str) -> None:
    plugin = get_plugin(family)
    knobs = plugin.knobs_model()()
    a = plugin.sample_scene(7, 2, knobs)
    b = plugin.sample_scene(7, 2, knobs)
    assert a.model_dump() == b.model_dump()


@pytest.mark.parametrize("family", ["evac", "gauge"])
def test_render_hash_stable(family: str, tmp_path: Path) -> None:
    plugin = get_plugin(family)
    knobs = plugin.knobs_model()()
    sc = plugin.sample_scene(7, 3, knobs)
    r1 = plugin.render(sc, tmp_path / "r1")
    r2 = plugin.render(sc, tmp_path / "r2")
    assert r1.image_sha256 == r2.image_sha256
    assert r1.image_path.is_file()


@pytest.mark.parametrize("family", ["evac", "gauge"])
def test_oracle1_present_for_each_skill(family: str) -> None:
    plugin = get_plugin(family)
    knobs = plugin.knobs_model()()
    sc = plugin.sample_scene(7, 4, knobs)
    rng = np.random.default_rng(7)
    checked = 0
    for sk in plugin.skills():
        if sk.preconditions(sc):
            continue
        q = sk.build_question(sc, rng)
        gold = plugin.oracle1(sc, q)
        assert gold.answer is not None
        ok, _val, _sev = sk.score(gold, gold.answer, sc)
        assert ok is True
        checked += 1
    assert checked >= 1


@pytest.mark.parametrize("family", ["evac", "gauge"])
def test_gates_run_without_exception(family: str, tmp_path: Path) -> None:
    plugin = get_plugin(family)
    knobs = plugin.knobs_model()()
    sc = plugin.sample_scene(7, 5, knobs)
    rr = plugin.render(sc, tmp_path)
    allowed = plugin.supported_gates() if hasattr(plugin, "supported_gates") else None
    res = run_item_gates(
        GateContext(scene=sc, render_meta=rr.render_meta, image_path=rr.image_path),
        stop_on_fail=False,
        allowed_gates=allowed,
    )
    assert isinstance(res, dict)


@pytest.mark.parametrize("family", ["evac", "gauge"])
def test_build_small_produces_valid_items(family: str, tmp_path: Path) -> None:
    out_dir = tmp_path / f"b_{family}"
    rep = build(family=family, base_seed=8, n=3, tier=0, out_dir=out_dir, workers=1)
    assert rep.n_scenes == 3
    assert rep.n_items > 0
    assert (out_dir / "items.jsonl").is_file()
    assert (out_dir / "MANIFEST.json").is_file()


@pytest.mark.parametrize("family", ["evac", "gauge"])
def test_golden_fixtures_match_oracle1(family: str) -> None:
    plugin = get_plugin(family)
    fixtures = plugin.conformance_fixtures()
    if family == "gauge":
        assert len(fixtures) == 5
    rng = np.random.default_rng(11)
    for fp in fixtures:
        sc_cls = type(plugin.sample_scene(7, 1, plugin.knobs_model()()))
        sc = sc_cls.model_validate_json(fp.read_text(encoding="utf-8"))
        for sk in plugin.skills():
            if not sk.preconditions(sc):
                q = sk.build_question(sc, rng)
                gold = plugin.oracle1(sc, q)
                assert gold.answer is not None
                break
