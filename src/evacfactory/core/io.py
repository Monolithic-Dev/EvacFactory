"""Atomic JSONL I/O and directory helpers."""

import json
import os
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from evacfactory.core.hashing import canonical_json

T = TypeVar("T", bound=BaseModel)


def ensure_dir(path: str | Path) -> Path:
    """Create directory (and parents) if it does not exist, and return its Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_jsonl(path: str | Path, records: Iterable[Any]) -> Path:
    """Atomically write records as canonical JSON lines via a temporary file + os.replace."""
    target = Path(path)
    ensure_dir(target.parent)
    tmp_path = target.with_name(f".{target.name}.tmp.{os.getpid()}")
    try:
        with tmp_path.open("wb") as f:
            for rec in records:
                f.write(canonical_json(rec))
                f.write(b"\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    return target


def iter_jsonl(path: str | Path, model: type[T] | None = None) -> Iterator[Any]:
    """Stream records from a JSONL file, optionally validating each with a Pydantic model."""
    p = Path(path)
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if not stripped:
                continue
            if model is not None:
                yield model.model_validate_json(stripped)
            else:
                yield json.loads(stripped)


def read_jsonl(path: str | Path, model: type[T] | None = None) -> list[Any]:
    """Read all records from a JSONL file into a list."""
    return list(iter_jsonl(path, model=model))
