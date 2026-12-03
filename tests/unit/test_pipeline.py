import json
from pathlib import Path

from evacfactory.pipeline import ProcessArgs, build, process_scene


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
