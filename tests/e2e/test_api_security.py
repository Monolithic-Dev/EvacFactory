"""Security tests for Phase 8 API (T-API-02, EC-36)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from evacfactory.api.deps import BuildStore
from evacfactory.api.errors import ApiError
from evacfactory.api.main import create_app


def test_invalid_id_chars_rejected() -> None:
    app = create_app(build_dir=Path("data/samples"), mode="replay")
    client = TestClient(app)
    for bad in ("bad$id", "a b", "x" * 120):
        r = client.get(f"/api/v1/items/{bad}")
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "invalid_id"


def test_path_traversal_blocked(tmp_path: Path) -> None:
    store = BuildStore(Path("data/samples"), data_dir=Path("data"))
    secret = tmp_path / "secret.txt"
    secret.write_text("top-secret", encoding="utf-8")

    try:
        store.safe_resolve("../secret.txt")
        raise AssertionError("Expected invalid_id for path traversal")
    except ApiError as exc:
        assert exc.code == "invalid_id"
        assert exc.status == 400

    app = create_app(build_dir=Path("data/samples"), mode="replay")
    client = TestClient(app)
    r = client.get("/api/v1/scenes/..%2F..%2Fetc%2Fpasswd")
    assert r.status_code in (400, 404)


def test_image_route_only_serves_data_dir() -> None:
    app = create_app(build_dir=Path("data/samples"), mode="replay")
    client = TestClient(app)
    r = client.get("/api/v1/images/not-a-sha.png")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_id"

    r_missing = client.get(f"/api/v1/images/{'0' * 64}.png")
    assert r_missing.status_code == 404
    assert r_missing.json()["error"]["code"] == "not_found"
