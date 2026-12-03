from pathlib import Path

from typer.testing import CliRunner

from evacfactory.cli import app
from evacfactory.pipeline import build, verify_build


def test_build_small_then_verify_passes(tmp_path: Path) -> None:
    bdir = tmp_path / "build"
    rep = build(base_seed=1, n=8, tier=0, out_dir=bdir, workers=2)
    assert rep.n_items > 0
    vrep = verify_build(bdir, strict=True)
    assert vrep.passed is True, (
        vrep.manifest_errors,
        vrep.gate_failures,
        vrep.oracle_disagreements,
    )

    runner = CliRunner()
    cli_res = runner.invoke(app, ["verify", "--build", str(bdir), "--strict"])
    assert cli_res.exit_code == 0, cli_res.output


def test_verify_detects_tampered_file(tmp_path: Path) -> None:
    bdir = tmp_path / "build"
    build(base_seed=1, n=4, tier=0, out_dir=bdir, workers=1)
    imgs = list((bdir / "images").rglob("*.png"))
    assert imgs
    data = imgs[0].read_bytes()
    imgs[0].write_bytes(data[:-1] + bytes([data[-1] ^ 0xFF]))

    runner = CliRunner()
    cli_res = runner.invoke(app, ["verify", "--build", str(bdir)])
    assert cli_res.exit_code == 1
    assert "hash_mismatch" in cli_res.output


def test_build_deterministic_hashes(tmp_path: Path) -> None:
    b1 = tmp_path / "b1"
    b2 = tmp_path / "b2"
    build(base_seed=7, n=6, tier=0, out_dir=b1, workers=1)
    build(base_seed=7, n=6, tier=0, out_dir=b2, workers=2)
    assert (b1 / "MANIFEST.json").read_bytes() == (b2 / "MANIFEST.json").read_bytes()
