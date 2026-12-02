from pathlib import Path

import pytest
from pydantic import ValidationError

from evacfactory.core.io import read_jsonl, write_jsonl
from evacfactory.core.schemas import Grid


def test_write_jsonl_atomic(tmp_path: Path) -> None:
    target = tmp_path / "sub" / "records.jsonl"
    records = [Grid(width=20, height=16), Grid(width=30, height=20)]
    write_jsonl(target, records)
    assert target.exists()
    leftover_tmp = list(target.parent.glob("*.tmp*"))
    assert leftover_tmp == []


def test_read_jsonl_validates_model(tmp_path: Path) -> None:
    target = tmp_path / "grids.jsonl"
    write_jsonl(target, [Grid(width=10, height=12)])
    loaded = read_jsonl(target, model=Grid)
    assert loaded == [Grid(width=10, height=12)]

    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"width": "not_an_int", "height": 10}\n', encoding="utf-8")
    with pytest.raises(ValidationError):
        read_jsonl(bad, model=Grid)
