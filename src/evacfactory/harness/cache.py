"""SQLite WAL LLM response cache with per-key asyncio single-flight locks."""

from __future__ import annotations

import asyncio
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evacfactory.core.hashing import canonical_json, sha256_bytes
from evacfactory.core.io import ensure_dir


@dataclass(frozen=True)
class CachedResponse:
    cache_key: str
    raw_text: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int
    finish_reason: str | None
    created_at: str


def cache_key(
    model_id: str,
    prompt_variant: str,
    system_sha: str,
    user_sha: str,
    image_sha256: str,
    params: dict[str, Any] | None = None,
    *,
    namespace: str = "",
) -> str:
    """Compute deterministic SHA-256 cache key."""
    p_str = sha256_bytes(canonical_json(params or {}))
    parts = [namespace, model_id, prompt_variant, system_sha, user_sha, image_sha256, p_str]
    return sha256_bytes("|".join(parts).encode("utf-8"))


class LLMCache:
    """SQLite-backed LLM response cache."""

    def __init__(self, path: Path) -> None:
        self.path = path
        ensure_dir(path.parent)
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS responses (
                cache_key TEXT PRIMARY KEY,
                raw_text TEXT NOT NULL,
                input_tokens INTEGER,
                output_tokens INTEGER,
                latency_ms INTEGER NOT NULL,
                finish_reason TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        self._conn.commit()
        self._locks: dict[str, asyncio.Lock] = {}

    def lock_for(self, key: str) -> asyncio.Lock:
        lock = self._locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[key] = lock
        return lock

    def get(self, key: str) -> CachedResponse | None:
        cur = self._conn.execute(
            "SELECT cache_key, raw_text, input_tokens, output_tokens, latency_ms, finish_reason, created_at "
            "FROM responses WHERE cache_key = ?",
            (key,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        return CachedResponse(*row)

    def put(
        self,
        key: str,
        raw_text: str,
        input_tokens: int | None,
        output_tokens: int | None,
        latency_ms: int,
        finish_reason: str | None,
    ) -> None:
        ts = datetime.now(tz=UTC).isoformat()
        self._conn.execute(
            """
            INSERT OR REPLACE INTO responses
            (cache_key, raw_text, input_tokens, output_tokens, latency_ms, finish_reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (key, raw_text, input_tokens, output_tokens, latency_ms, finish_reason, ts),
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()
