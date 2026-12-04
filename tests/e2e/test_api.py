"""Phase 8 API endpoint tests (T-API-01, T-API-04, EC-37, rate limit, timeout fallback)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from evacfactory.api.deps import BuildStore
from evacfactory.api.main import create_app
from evacfactory.core.schemas import Response


def _make_replay_runs(tmp_path: Path, sample_build: Path) -> Path:
    store = BuildStore(sample_build)
    items = store.list_items()
    run_dir = tmp_path / "runs" / "r001"
    run_dir.mkdir(parents=True, exist_ok=True)
    lines = []
    for it in items[:5]:
        resp = Response(
            run_id="r001",
            item_id=it.item_id,
            model_id="sample-replay-model",
            provider="replay",
            prompt_variant="p1",
            raw_text=json.dumps({"answer": it.answer, "confidence": 0.9}),
            parsed={"answer": it.answer, "confidence": 0.9},
            parse_ok=True,
            format_failure=False,
            latency_ms=120,
            cache_key=f"k-{it.item_id}",
            source="replay",
            ts="2026-12-03T00:00:00Z",
        )
        lines.append(resp.model_dump_json())
    (run_dir / "responses.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tmp_path / "runs"


def test_health() -> None:
    app = create_app(build_dir=Path("data/samples"), mode="replay")
    client = TestClient(app)
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["mode"] == "replay"
    assert "version" in body and "commit" in body


def test_models_list(tmp_path: Path) -> None:
    runs_dir = _make_replay_runs(tmp_path, Path("data/samples"))
    app = create_app(build_dir=Path("data/samples"), mode="replay", runs_dir=runs_dir)
    client = TestClient(app)
    r = client.get("/api/v1/models")
    assert r.status_code == 200
    assert isinstance(r.json(), list)
    assert len(r.json()) >= 1


def test_get_item_hides_gold_unless_reveal() -> None:
    app = create_app(build_dir=Path("data/samples"), mode="replay")
    client = TestClient(app)
    first = app.state.store.list_items()[0]

    r_pub = client.get(f"/api/v1/items/{first.item_id}")
    assert r_pub.status_code == 200
    pub_data = r_pub.json()
    assert "answer" not in pub_data
    assert "answer_aux" not in pub_data
    assert "oracle" not in pub_data
    assert "elements" not in pub_data["evidence"]

    r_rev = client.get(f"/api/v1/items/{first.item_id}?reveal=true")
    assert r_rev.status_code == 200
    assert "answer" in r_rev.json()


def test_ask_replay_returns_scored_result(tmp_path: Path) -> None:
    runs_dir = _make_replay_runs(tmp_path, Path("data/samples"))
    app = create_app(build_dir=Path("data/samples"), mode="replay", runs_dir=runs_dir)
    client = TestClient(app)
    first = app.state.store.list_items()[0]

    r = client.post(
        f"/api/v1/items/{first.item_id}/ask",
        json={"model_id": "sample-replay-model", "prompt_variant": "p1", "mode": "replay"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["source"] == "replay"
    assert data["correct"] is True
    assert data["gold"] == first.answer


def test_ask_rate_limited_after_10(tmp_path: Path) -> None:
    app = create_app(build_dir=Path("data/samples"), mode="live", runs_dir=tmp_path / "empty_runs")
    client = TestClient(app)
    first = app.state.store.list_items()[0]

    for _ in range(10):
        r = client.post(
            f"/api/v1/items/{first.item_id}/ask",
            json={"model_id": "nonexistent-live-model", "prompt_variant": "p1", "mode": "live"},
        )
        assert r.status_code in (503, 402, 200)

    r11 = client.post(
        f"/api/v1/items/{first.item_id}/ask",
        json={"model_id": "nonexistent-live-model", "prompt_variant": "p1", "mode": "live"},
    )
    assert r11.status_code == 429
    assert r11.json()["error"]["code"] == "rate_limited"


@pytest.mark.slow
def test_create_scene_live_returns_group() -> None:
    app = create_app(build_dir=Path("data/samples"), mode="live")
    client = TestClient(app)
    r = client.post(
        "/api/v1/scenes",
        json={"seed": 7, "skill_id": "sk02_nearest_exit", "band": "easy", "variants": ["orig"]},
    )
    assert r.status_code == 201
    body = r.json()
    assert len(body["items"]) >= 1
    assert "answer" not in body["items"][0]


def test_create_scene_timeout_falls_back_to_sample(monkeypatch: pytest.MonkeyPatch) -> None:
    import evacfactory.api.routes.scenes as scenes_mod

    def _slow_gen(*_args, **_kwargs):
        time.sleep(3.5)
        raise RuntimeError("should have timed out")

    monkeypatch.setattr(scenes_mod, "_generate_live_group_sync", _slow_gen)
    app = create_app(build_dir=Path("data/samples"), mode="live")
    client = TestClient(app)
    r = client.post("/api/v1/scenes", json={"seed": 7, "skill_id": "sk02_nearest_exit"})
    assert r.status_code == 201
    body = r.json()
    assert body["fallback"] is True
    assert body["reason"] == "timeout"
    assert len(body["items"]) >= 1


def test_edit_toggle_blocked_changes_gold() -> None:
    app = create_app(build_dir=Path("data/samples"), mode="live")
    client = TestClient(app)
    first = app.state.store.list_items()[0]
    sc = app.state.store.get_scene(first.scene_id)
    assert sc is not None
    edited_items = []
    for door in sc.doors[:2]:
        response = client.post(
            "/api/v1/edits",
            json={
                "scene_id": sc.scene_id,
                "skill_id": first.skill_id.value,
                "persona": first.persona.value,
                "edit": {"type": "toggle_blocked", "target_id": door.id},
            },
        )
        assert response.status_code == 201
        body = response.json()
        assert isinstance(body["gold_changed"], bool)
        assert isinstance(body["oracle_agree"], bool)
        edited_items.append(body["items"][0])
    old, new = edited_items
    assert old["item_id"] != new["item_id"]
    stored = client.get(f"/api/v1/items/{old['item_id']}").json()
    assert stored["image_sha256"] == old["image_sha256"]
    meta = client.get(f"/api/v1/scenes/{old['scene_id']}/render-meta")
    assert meta.status_code == 200


def test_edit_on_twin_scene_rejected() -> None:
    app = create_app(build_dir=Path("data/samples"), mode="live")
    client = TestClient(app)
    first = app.state.store.list_items()[0]
    sc = app.state.store.get_scene(first.scene_id)
    assert sc is not None

    # Register a twin scene copy with variant=flip
    from evacfactory.core.schemas import Variant

    twin_sc = sc.model_copy(deep=True)
    twin_sc.scene_id = f"{sc.scene_id}-twin"
    twin_sc.variant = Variant.FLIP
    app.state.store._ensure_loaded()
    app.state.store._scenes[twin_sc.scene_id] = twin_sc

    r = client.post(
        "/api/v1/edits",
        json={
            "scene_id": twin_sc.scene_id,
            "edit": {"type": "toggle_blocked", "target_id": sc.doors[0].id},
        },
    )
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "mode_not_supported"


def test_openapi_matches_spec() -> None:
    app = create_app(build_dir=Path("data/samples"), mode="replay")
    spec = app.openapi()
    paths = spec["paths"]
    expected = [
        ("/api/v1/health", "get"),
        ("/api/v1/models", "get"),
        ("/api/v1/scenes", "post"),
        ("/api/v1/scenes/{scene_id}", "get"),
        ("/api/v1/scenes/{scene_id}/render-meta", "get"),
        ("/api/v1/images/{image_sha256}.png", "get"),
        ("/api/v1/items/{item_id}", "get"),
        ("/api/v1/items/{item_id}/overlay", "get"),
        ("/api/v1/items/{item_id}/proof", "get"),
        ("/api/v1/items/{item_id}/ask", "post"),
        ("/api/v1/items/{item_id}/score", "post"),
        ("/api/v1/edits", "post"),
        ("/api/v1/results/summary", "get"),
        ("/api/v1/validity-card", "get"),
    ]
    for path, method in expected:
        assert path in paths, f"Missing OpenAPI path: {path}"
        assert method in paths[path], f"Missing {method} on {path}"
