"""Smoke test loading data/samples/ via BuildStore and FastAPI TestClient."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from evacfactory.api.deps import BuildStore
from evacfactory.api.main import create_app


def test_samples_build_store_loads() -> None:
    samples = Path("data/samples")
    store = BuildStore(samples)
    items = store.list_items()
    assert len(items) > 0
    first = items[0]
    assert store.get_item(first.item_id) is not None
    assert store.get_scene(first.scene_id) is not None
    assert store.image_path(first.image_sha256) is not None

    app = create_app(build_dir=samples, mode="replay")
    client = TestClient(app)
    r = client.get(f"/api/v1/items/{first.item_id}")
    assert r.status_code == 200
    assert "answer" not in r.json()
