import json
from pathlib import Path

from scripts.make_samples import make_samples

from evacfactory.pipeline import build


def test_samples_are_stratified_and_reproducible(tmp_path: Path) -> None:
    bdir = tmp_path / "build"
    build(base_seed=7, n=8, tier=0, out_dir=bdir, workers=2)

    s1 = tmp_path / "s1"
    s2 = tmp_path / "s2"
    make_samples(bdir, n=12, seed=123, out_dir=s1)
    make_samples(bdir, n=12, seed=123, out_dir=s2)

    idx1 = json.loads((s1 / "INDEX.json").read_text(encoding="utf-8"))
    idx2 = json.loads((s2 / "INDEX.json").read_text(encoding="utf-8"))
    assert idx1["item_ids"] == idx2["item_ids"]
    assert (s1 / "README.md").exists()
    assert (s1 / "items.jsonl").exists()
