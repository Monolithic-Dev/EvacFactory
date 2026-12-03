"""Tests for Phase 7 learned shortcut baselines (B05/B06/B07) and shortcut_audit."""

from __future__ import annotations

import json
from pathlib import Path

from evacfactory.analysis.shortcut_audit import run_shortcut_audit
from evacfactory.core.io import ensure_dir, write_jsonl
from evacfactory.core.schemas import (
    AnswerType,
    Band,
    Difficulty,
    Evidence,
    Item,
    OracleResult,
    SkillId,
    Variant,
)
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.scene import sample_scene


def _write_synthetic_build(
    build_dir: Path,
    split: str,
    scene_seed_offset: int,
    n_items: int = 24,
) -> set[str]:
    ensure_dir(build_dir)
    scenes = []
    items = []
    scene_ids: set[str] = set()
    for i in range(n_items):
        sc = sample_scene(7, scene_seed_offset + i, knobs=EvacKnobs(n_rooms=10))
        scenes.append(sc.model_dump())
        scene_ids.add(sc.scene_id)
        # Plant a strong lexical leak: "alpha" -> E1, "beta" -> E2
        ans = "E1" if i % 2 == 0 else "E2"
        q_prefix = (
            "Alpha token always means first" if i % 2 == 0 else "Beta token always means second"
        )
        it = Item(
            item_id=f"{split}-it-{i}",
            group_id=f"grp-{i}",
            scene_id=sc.scene_id,
            build_id=f"b-{split}",
            base_seed=7,
            index=i,
            skill_id=SkillId.SK02_NEAREST_EXIT,
            variant=Variant.ORIG,
            question_text=f"{q_prefix} exit?",
            answer_type=AnswerType.CHOICE,
            options=["Cannot be determined", "No exit is reachable", "E1", "E2"],
            answer=ans,
            image_path="",
            image_sha256="0" * 64,
            idbuf_path="",
            overlay_path="",
            difficulty=Difficulty(score=0.5, band=Band.MEDIUM, knobs={"n_rooms": len(sc.rooms)}),
            evidence=Evidence(elements=[], min_visibility=1.0),
            oracle=OracleResult(o1_answer=ans, o2_answer=ans, o2_status="ok"),
            severity_rule="blocked_as_safety_critical",
        )
        items.append(it.model_dump())
    write_jsonl(build_dir / "scenes.jsonl", scenes)
    write_jsonl(build_dir / "items.jsonl", items)
    return scene_ids


def test_no_scene_overlap_between_train_and_test(tmp_path: Path) -> None:
    tr_dir = tmp_path / "train"
    te_dir = tmp_path / "test"
    tr_ids = _write_synthetic_build(tr_dir, "train", scene_seed_offset=100, n_items=12)
    te_ids = _write_synthetic_build(te_dir, "test", scene_seed_offset=200, n_items=12)
    assert tr_ids.isdisjoint(te_ids)


def test_learned_baseline_flags_planted_leak(tmp_path: Path) -> None:
    tr_dir = tmp_path / "train"
    te_dir = tmp_path / "test"
    _write_synthetic_build(tr_dir, "train", scene_seed_offset=1000, n_items=30)
    _write_synthetic_build(te_dir, "test", scene_seed_offset=2000, n_items=30)

    rep = run_shortcut_audit(tr_dir, te_dir, out_dir=tmp_path / "reports")
    assert rep.report_path.is_file()
    assert rep.results["B05_learned_text"]["overall"] > 0.85
    assert rep.any_leak is True
    assert (te_dir / "baselines" / "B05_learned_text.json").is_file()
    b05 = json.loads((te_dir / "baselines" / "B05_learned_text.json").read_text(encoding="utf-8"))
    assert b05["any_leak"] is True
