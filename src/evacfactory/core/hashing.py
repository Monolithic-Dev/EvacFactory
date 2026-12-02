"""Canonical JSON serialization and SHA-256 hashing utilities."""

import json
from hashlib import sha256
from pathlib import Path
from typing import Any

from pydantic import BaseModel


def _round_floats(obj: Any, decimals: int = 3) -> Any:
    """Recursively round floats to `decimals` decimal places for canonical hashing."""
    if isinstance(obj, BaseModel):
        return _round_floats(obj.model_dump(mode="json"), decimals=decimals)
    if isinstance(obj, float):
        val = round(obj, decimals)
        return 0.0 if val == 0.0 else val
    if isinstance(obj, dict):
        return {str(k): _round_floats(v, decimals=decimals) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_round_floats(v, decimals=decimals) for v in obj]
    return obj


def canonical_json(obj: Any) -> bytes:
    """Serialize `obj` to UTF-8 canonical JSON with sorted keys and 3-dp rounded floats."""
    normalized = _round_floats(obj, decimals=3)
    text = json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return text.encode("utf-8")


def sha256_bytes(b: bytes) -> str:
    """Return lowercase hex SHA-256 digest of bytes."""
    return sha256(b).hexdigest()


def sha256_file(path: str | Path) -> str:
    """Return lowercase hex SHA-256 digest of a file's contents."""
    h = sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def config_hash(obj: Any) -> str:
    """Return 'sha256:<hex>' digest of canonical JSON for `obj`."""
    return f"sha256:{sha256_bytes(canonical_json(obj))}"
