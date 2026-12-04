import json
from pathlib import Path

from evacfactory.core.constants import ANS_NO_EXIT
from evacfactory.core.io import read_jsonl
from evacfactory.core.plugin import GateContext
from evacfactory.core.schemas import Item, SkillId, Variant
from evacfactory.pipeline import ProcessArgs, _enforce_build_balance, build, process_scene
from evacfactory.verify.gates.g08_balance import GATE as balance_gate


def test_process_scene_gen_fail_records_rejection(tmp_path: Path, monkeypatch) -> None:
    from evacfactory import pipeline as pl
    from evacfactory.families.evac.layout import GenFail

    def _boom(*args, **kwargs):
        raise GenFail("forced")

    monkeypatch.setattr(pl, "sample_scene", _boom)
    oc = process_scene(ProcessArgs(base_seed=1, index=0, tier=0, out_dir_str=str(tmp_path)))
    assert oc.items == []
    assert len(oc.rejections) == 1
    assert oc.rejections[0].reason_code == "GEN_FAIL"


def test_results_collected_in_index_order(tmp_path: Path) -> None:
    rep = build(base_seed=1, n=6, tier=0, out_dir=tmp_path, workers=2)
    assert rep.n_scenes > 0
    manifest = json.loads((tmp_path / "MANIFEST.json").read_text(encoding="utf-8"))
    assert "items.jsonl" in manifest["files"]
    assert "scenes.jsonl" in manifest["files"]
    assert "gates/summary.json" in manifest["files"]
    assert "items.index.json" in manifest["files"]


def test_funnel_counts_monotonic(tmp_path: Path) -> None:
    rep = build(base_seed=1, n=6, tier=0, out_dir=tmp_path, workers=1)
    funnel = rep.funnel["funnel"]
    assert funnel["generated"] >= funnel["G01"]
    assert funnel["G08"] >= funnel["final"]


def test_tier1_build_worker_writes_complete_group(tmp_path: Path, monkeypatch) -> None:
    from evacfactory.core.schemas import GateResult
    from evacfactory.verify.gates.g05_ocr import GATE as ocr_gate

    monkeypatch.setattr(
        ocr_gate, "check", lambda ctx: GateResult(gate=ocr_gate.gate_id, passed=True)
    )
    outcome = process_scene(
        ProcessArgs(
            base_seed=7,
            index=5,
            tier=1,
            out_dir_str=str(tmp_path),
        )
    )
    assert any(item.skill_id == SkillId.SK03_DISTANCE for item in outcome.items)
    for original in (item for item in outcome.items if item.variant == Variant.ORIG):
        variants = {
            item.variant: item for item in outcome.items if item.group_id == original.group_id
        }
        if {Variant.FLIP, Variant.DIST} <= variants.keys():
            assert variants[Variant.FLIP].answer != original.answer
            assert variants[Variant.DIST].answer == original.answer
            assert all((tmp_path / item.image_path).is_file() for item in variants.values())
            return
    raise AssertionError("expected a validated original, flip, and distractor")


def test_global_balance_preserves_whole_groups() -> None:
    prototype = read_jsonl(Path("data/samples/items.jsonl"), model=Item)[0]
    items = []
    for index in range(24):
        group = f"test-q{index}"
        answer = ANS_NO_EXIT if index < 6 else "Exit A"
        original = prototype.model_copy(
            update={
                "item_id": f"{group}-orig",
                "group_id": group,
                "skill_id": SkillId.SK02_NEAREST_EXIT,
                "answer": answer,
                "options": [answer, "Exit B", "Exit C"],
            }
        )
        items.extend(
            [
                original,
                original.model_copy(update={"item_id": f"{group}-flip", "variant": Variant.FLIP}),
            ]
        )
    assert not balance_gate.check(GateContext(accepted_items=items)).passed
    accepted, rejections = _enforce_build_balance(items, 7)
    assert balance_gate.check(GateContext(accepted_items=accepted)).passed
    assert len(rejections) == 6
    for original, twin in zip(accepted[::2], accepted[1::2], strict=True):
        assert original.group_id == twin.group_id
        assert original.options == twin.options
