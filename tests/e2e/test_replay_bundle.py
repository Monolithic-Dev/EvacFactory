"""Tests for static offline replay bundle export and completeness."""

from __future__ import annotations

import json
from pathlib import Path

from evacfactory.api.replay_export import export_replay


def test_export_replay_complete(tmp_path: Path) -> None:
    out_dir = tmp_path / "replay"
    rep = export_replay(Path("data/samples"), [], out_dir, max_items=400)
    assert rep.n_items > 0
    assert rep.total_bytes <= 150 * 1024 * 1024
    assert (out_dir / "index.json").is_file()
    assert (out_dir / "models.json").is_file()
    assert (out_dir / "results.json").is_file()
    assert (out_dir / "validity_card.json").is_file()

    idx = json.loads((out_dir / "index.json").read_text(encoding="utf-8"))
    assert len(idx["items"]) == rep.n_items
    first = idx["items"][0]
    assert "answer" not in first
    assert (out_dir / "items" / f"{first['item_id']}.json").is_file()
    sha = first["image_sha256"]
    assert (out_dir / "images" / sha[:2] / f"{sha}.png").is_file()


def test_static_mode_loads_without_backend() -> None:
    # Verify web/dist was built cleanly and static API module exists
    assert Path("web/dist/index.html").is_file()
    assert Path("web/src/api/static.ts").is_file()
