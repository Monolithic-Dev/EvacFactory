from pathlib import Path

from typer.testing import CliRunner

from evacfactory.cli import app
from evacfactory.core.io import read_jsonl
from evacfactory.core.schemas import Item
from evacfactory.pipeline import generate_items


def test_generate_items_small(tmp_path: Path) -> None:
    bundles = list(generate_items(base_seed=1, n=10, tier=0, out_dir=tmp_path, render=True))
    assert len(bundles) == 10
    total_items = sum(len(b.items) for b in bundles)
    assert total_items > 0
    for b in bundles:
        for item in b.items:
            assert (tmp_path / item.image_path).exists()


def test_cli_build_smoke(tmp_path: Path) -> None:
    runner = CliRunner()
    res = runner.invoke(
        app,
        ["build", "--seed", "1", "--n", "8", "--tier", "0", "--no-verify", "--out", str(tmp_path)],
    )
    assert res.exit_code == 0, res.output
    items = read_jsonl(tmp_path / "items.jsonl", model=Item)
    assert len(items) > 0
