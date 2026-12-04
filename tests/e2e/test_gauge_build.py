"""E2E tests for Gauge build, verify, SVD Oracle 2, and Validity Card second_family."""

from __future__ import annotations

import asyncio
import math
from pathlib import Path

import numpy as np
import pandas as pd

from evacfactory.analysis.card import build_card
from evacfactory.core.config import ModelEntry, ModelsConfig
from evacfactory.core.io import read_jsonl
from evacfactory.core.plugin import GateContext
from evacfactory.core.schemas import Item
from evacfactory.families.gauge import GaugePlugin
from evacfactory.families.gauge.render import value_to_angle_deg
from evacfactory.families.gauge.schemas import GaugeScene
from evacfactory.harness.runner import run_eval
from evacfactory.pipeline import build, verify_build
from evacfactory.verify.gates.g06_oracle_agree import GATE as oracle_gate
from evacfactory.verify.oracle2.gauge import GaugeOracle2, estimate_angle_from_pixels


def test_gauge_build_verify_and_card(tmp_path: Path) -> None:
    bdir = tmp_path / "b0008-g0"
    rep = build(family="gauge", base_seed=8, n=6, tier=0, out_dir=bdir, workers=1)
    assert rep.n_scenes == 6
    assert rep.n_items >= 24
    items = read_jsonl(bdir / "items.jsonl", model=Item)
    assert len({item.skill_id for item in items}) == 6
    assert all(item.oracle.agree and item.oracle.o2_answer is not None for item in items)

    vrep = verify_build(bdir, strict=True)
    assert vrep.passed is True
    assert not vrep.manifest_errors

    model = ModelEntry(id="gauge-mock", provider="mock", api_model="perfect")
    runs = tmp_path / "runs"
    asyncio.run(
        run_eval(
            bdir,
            [model.id],
            sample=4,
            models_config=ModelsConfig(models=[model]),
            cache_path=tmp_path / "cache.sqlite",
            runs_root=runs,
        )
    )
    scores = pd.read_parquet(runs / "r001" / "scores.parquet")
    assert len(scores) == 4
    assert scores["correct"].all()

    card = build_card(
        Path("data/samples"),
        [],
        out_md=tmp_path / "VALIDITY_CARD.md",
        out_json=tmp_path / "validity_card.json",
        reports_dir=tmp_path / "reports",
        second_family_build=bdir,
    )
    assert card.data["second_family"]["family"] == "gauge"
    assert card.data["second_family"]["conformance"] is True
    assert card.data["second_family"]["n_items"] == rep.n_items
    assert card.data["second_family"]["oracle2_status"] == "verified"

    # Keep the original scene and gold but replace the visible needle with a different reading.
    item = next(item for item in items if item.skill_id == "gk01_read_value")
    scene = next(
        scene
        for scene in read_jsonl(bdir / "scenes.jsonl", model=GaugeScene)
        if scene.scene_id == item.scene_id
    )
    changed = scene.model_copy(deep=True)
    dial = next(dial for dial in changed.dials if dial.id == item.answer_aux["dial_id"])
    dial.value = dial.max if dial.value < (dial.min + dial.max) / 2 else dial.min
    rendered = GaugePlugin().render(changed, tmp_path / "mutation")
    result = oracle_gate.check(
        GateContext(
            scene=scene, item=item, image_path=rendered.image_path, render_meta=rendered.render_meta
        )
    )
    assert not result.passed
    assert result.reason_code == "O2_DISAGREE"


def test_gauge_oracle2_svd_recovers_value() -> None:
    o2 = GaugeOracle2()
    cx, cy = 100.0, 100.0
    true_val = 6.5
    ang_deg = value_to_angle_deg(true_val, 0.0, 10.0)
    ang_rad = math.radians(ang_deg)
    pts = np.array(
        [[cx + r * math.cos(ang_rad), cy + r * math.sin(ang_rad)] for r in range(5, 60)],
        dtype=float,
    )
    est_ang = estimate_angle_from_pixels(pts, (cx, cy))
    est_val = o2.angle_to_value(est_ang, 0.0, 10.0)
    assert abs(est_val - true_val) <= 0.2
