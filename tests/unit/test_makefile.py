from pathlib import Path

import pytest

from evacfactory.pipeline import build, verify_build


@pytest.mark.slow
def test_make_verify_exits_zero(tmp_path: Path) -> None:
    build(base_seed=1, n=5, tier=0, out_dir=tmp_path, workers=1)
    vrep = verify_build(tmp_path, strict=True)
    assert vrep.passed is True
