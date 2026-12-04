"""API dependencies: ID validation, safe BuildStore, rate limiting, and optional bearer auth."""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from fastapi import Header, Request

from evacfactory.api.errors import invalid_id, rate_limited, unauthorized
from evacfactory.core.constants import ID_REGEX
from evacfactory.core.io import iter_jsonl
from evacfactory.core.schemas import Item, RenderMeta, SceneSpec
from evacfactory.harness.replay import ReplayStore

ID_RE = re.compile(ID_REGEX)
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def validate_id(value: str, field: str = "id") -> str:
    """Validate an identifier against ID_REGEX and reject path traversal tokens."""
    if not value or ".." in value or "/" in value or "\\" in value or not ID_RE.match(value):
        raise invalid_id(field, value)
    return value


def validate_sha(value: str, field: str = "image_sha256") -> str:
    """Validate a 64-char lowercase hex SHA-256."""
    if not value or not SHA_RE.match(value):
        raise invalid_id(field, value)
    return value


@dataclass
class Settings:
    mode: Literal["live", "replay"]
    data_dir: Path
    max_usd: float
    demo_token: str | None


def get_settings() -> Settings:
    raw_mode = os.getenv("EVACFACTORY_MODE", "replay").strip().lower()
    mode: Literal["live", "replay"] = "live" if raw_mode == "live" else "replay"
    data_dir = Path(os.getenv("EVACFACTORY_DATA_DIR", "data")).resolve()
    try:
        max_usd = float(os.getenv("EVACFACTORY_MAX_USD", "10.0"))
    except ValueError:
        max_usd = 10.0
    token = os.getenv("DEMO_TOKEN")
    return Settings(
        mode=mode,
        data_dir=data_dir,
        max_usd=max_usd,
        demo_token=token.strip() if token and token.strip() else None,
    )


async def require_token(authorization: str | None = Header(default=None)) -> None:
    """Enforce Bearer token auth only when `DEMO_TOKEN` is configured."""
    expected = os.getenv("DEMO_TOKEN", "").strip()
    if not expected:
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise unauthorized()
    provided = authorization.removeprefix("Bearer ").strip()
    if provided != expected:
        raise unauthorized()


class RateLimiter:
    """In-memory sliding-window rate limiter keyed by client IP (10 live asks/min/client)."""

    def __init__(self, max_calls: int = 10, window_s: float = 60.0) -> None:
        self.max_calls = max_calls
        self.window_s = window_s
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_s
        with self._lock:
            recent = [t for t in self._hits[client_key] if t > cutoff]
            if len(recent) >= self.max_calls:
                self._hits[client_key] = recent
                raise rate_limited(
                    f"exceeded {self.max_calls} live asks per {int(self.window_s)}s",
                    {"client": client_key, "limit": self.max_calls},
                )
            recent.append(now)
            self._hits[client_key] = recent


class BuildStore:
    """Lazy, path-safe reader for a build directory plus ephemeral live session dirs."""

    def __init__(self, build_dir: Path, data_dir: Path | None = None) -> None:
        self.build_dir = build_dir.resolve()
        self.data_dir = (data_dir or Path(os.getenv("EVACFACTORY_DATA_DIR", "data"))).resolve()
        self._loaded = False
        self._lock = threading.Lock()
        self._items: dict[str, Item] = {}
        self._items_by_group: dict[str, list[Item]] = defaultdict(list)
        self._items_by_scene: dict[str, list[Item]] = defaultdict(list)
        self._scenes: dict[str, SceneSpec] = {}
        self._session_dirs: dict[str, Path] = {}
        self._item_roots: dict[str, Path] = {}
        self._scene_roots: dict[str, Path] = {}
        self._baselines_cache: dict[str, Any] | None = None
        self._audit_summary_cache: dict[str, Any] | None = None

    def _allowed_roots(self) -> list[Path]:
        roots = [self.data_dir, self.build_dir]
        roots.extend(self._session_dirs.values())
        return roots

    def safe_resolve(self, rel_path: str | Path, base: Path | None = None) -> Path:
        """Resolve `rel_path` under `base` and assert it stays inside allowed roots (EC-36)."""
        root = (base or self.build_dir).resolve()
        candidate = (root / rel_path).resolve()
        if not candidate.is_relative_to(root):
            raise invalid_id("path", str(rel_path))
        if not any(candidate.is_relative_to(r) for r in self._allowed_roots()):
            raise invalid_id("path", str(rel_path))
        return candidate

    def _ensure_loaded(self) -> None:
        with self._lock:
            if self._loaded:
                return
            items_path = self.build_dir / "items.jsonl"
            if items_path.is_file():
                for it in iter_jsonl(items_path, model=Item):
                    self._items[it.item_id] = it
                    self._items_by_group[it.group_id].append(it)
                    self._items_by_scene[it.scene_id].append(it)
                    self._item_roots[it.item_id] = self.build_dir
            scenes_path = self.build_dir / "scenes.jsonl"
            if scenes_path.is_file():
                for sc in iter_jsonl(scenes_path, model=SceneSpec):
                    self._scenes[sc.scene_id] = sc
                    self._scene_roots[sc.scene_id] = self.build_dir
            self._loaded = True

    def register_session(
        self,
        session_dir: Path,
        scenes: list[SceneSpec],
        items: list[Item],
    ) -> None:
        """Register live-generated scenes/items from a UUID session directory."""
        self._ensure_loaded()
        sdir = session_dir.resolve()
        with self._lock:
            self._session_dirs[sdir.name] = sdir
            for sc in scenes:
                self._scenes[sc.scene_id] = sc
                self._scene_roots[sc.scene_id] = sdir
            for it in items:
                self._items[it.item_id] = it
                if it not in self._items_by_group[it.group_id]:
                    self._items_by_group[it.group_id].append(it)
                if it not in self._items_by_scene[it.scene_id]:
                    self._items_by_scene[it.scene_id].append(it)
                self._item_roots[it.item_id] = sdir

    def list_items(self) -> list[Item]:
        self._ensure_loaded()
        return list(self._items.values())

    def get_item(self, item_id: str) -> Item | None:
        validate_id(item_id, "item_id")
        self._ensure_loaded()
        return self._items.get(item_id)

    def get_group_items(self, group_id: str) -> list[Item]:
        validate_id(group_id, "group_id")
        self._ensure_loaded()
        return list(self._items_by_group.get(group_id, []))

    def get_scene_items(self, scene_id: str) -> list[Item]:
        validate_id(scene_id, "scene_id")
        self._ensure_loaded()
        return list(self._items_by_scene.get(scene_id, []))

    def get_scene(self, scene_id: str) -> SceneSpec | None:
        validate_id(scene_id, "scene_id")
        self._ensure_loaded()
        return self._scenes.get(scene_id)

    def item_root(self, item_id: str) -> Path:
        self._ensure_loaded()
        return self._item_roots.get(item_id, self.build_dir)

    def scene_root(self, scene_id: str) -> Path:
        self._ensure_loaded()
        return self._scene_roots.get(scene_id, self.build_dir)

    def get_render_meta(self, scene_id: str, variant: str = "orig") -> RenderMeta | None:
        validate_id(scene_id, "scene_id")
        self._ensure_loaded()
        root = self.scene_root(scene_id)
        candidates = [
            f"render_meta/{scene_id}.json",
            f"render_meta/{scene_id}-{variant}.json",
        ]
        for rel in candidates:
            p = self.safe_resolve(rel, base=root)
            if p.is_file():
                return RenderMeta.model_validate_json(p.read_text(encoding="utf-8"))
        # Also search items belonging to this scene for a matching variant image_sha
        for it in self._items_by_scene.get(scene_id, []):
            if it.variant.value == variant:
                for rel in (
                    f"render_meta/{it.image_sha256}.json",
                    f"render_meta/{it.scene_id}.json",
                ):
                    alt = self.safe_resolve(rel, base=root)
                    if alt.is_file():
                        return RenderMeta.model_validate_json(alt.read_text(encoding="utf-8"))
        for it in self._items_by_scene.get(scene_id, []):
            alt = self.safe_resolve(f"render_meta/{it.image_sha256}.json", base=root)
            if alt.is_file():
                return RenderMeta.model_validate_json(alt.read_text(encoding="utf-8"))
        return None

    def image_path(self, sha: str) -> Path | None:
        validate_sha(sha, "image_sha256")
        self._ensure_loaded()
        rel = Path("images") / sha[:2] / f"{sha}.png"
        for root in [self.build_dir, *self._session_dirs.values()]:
            cand = self.safe_resolve(rel, base=root)
            if cand.is_file():
                return cand
        return None

    def overlay_path(self, item_id: str) -> Path | None:
        it = self.get_item(item_id)
        if it is None or not it.overlay_path:
            return None
        root = self.item_root(item_id)
        cand = self.safe_resolve(it.overlay_path, base=root)
        return cand if cand.is_file() else None

    def load_baselines(self) -> dict[str, Any]:
        if self._baselines_cache is not None:
            return self._baselines_cache
        out: dict[str, Any] = {}
        bdir = self.build_dir / "baselines"
        if bdir.is_dir():
            for p in sorted(bdir.glob("*.json")):
                try:
                    out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    continue
        self._baselines_cache = out
        return out

    def load_audit_summary(self) -> dict[str, Any]:
        if self._audit_summary_cache is not None:
            return self._audit_summary_cache
        p = self.build_dir / "audit" / "summary.json"
        if p.is_file():
            try:
                self._audit_summary_cache = cast(
                    dict[str, Any], json.loads(p.read_text(encoding="utf-8"))
                )
                return self._audit_summary_cache
            except json.JSONDecodeError:
                pass
        self._audit_summary_cache = {"in_sample": False}
        return self._audit_summary_cache


def cleanup_old_sessions(sessions_root: Path, max_age_hours: float = 6.0) -> int:
    """Remove ephemeral `data/demo_sessions/<uuid>` directories older than `max_age_hours`."""
    if not sessions_root.is_dir():
        return 0
    cutoff = time.time() - max_age_hours * 3600.0
    removed = 0
    for child in sessions_root.iterdir():
        if child.is_dir():
            try:
                if child.stat().st_mtime < cutoff:
                    shutil.rmtree(child, ignore_errors=True)
                    removed += 1
            except OSError:
                continue
    return removed


def get_store(request: Request) -> BuildStore:
    return cast(BuildStore, request.app.state.store)


def get_replay(request: Request) -> ReplayStore:
    return cast(ReplayStore, request.app.state.replay_store)


def get_rate_limiter(request: Request) -> RateLimiter:
    return cast(RateLimiter, request.app.state.rate_limiter)


def get_app_mode(request: Request) -> Literal["live", "replay"]:
    return cast(Literal["live", "replay"], request.app.state.mode)
