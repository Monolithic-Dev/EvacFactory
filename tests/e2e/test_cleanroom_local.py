"""Clean-room offline build + verify test (T-PLT-01)."""

from __future__ import annotations

from pathlib import Path

import pytest

from evacfactory.pipeline import build, verify_build


@pytest.mark.slow
def test_make_verify_in_container(tmp_path: Path) -> None:
    out_dir = tmp_path / "cleanroom_b0007"
    rep = build(family="evac", base_seed=7, n=4, tier=0, out_dir=out_dir, workers=1)
    assert rep.n_scenes == 4
    assert rep.n_items > 0

    vrep = verify_build(out_dir, strict=True)
    assert vrep.passed is True
    assert not vrep.manifest_errors
    assert not vrep.gate_failures
