"""Offline replay store loading pre-recorded responses from runs/<run_id>/responses.jsonl."""

from __future__ import annotations

from pathlib import Path

from evacfactory.core.io import iter_jsonl
from evacfactory.core.schemas import Response


class ReplayStore:
    """In-memory index of cached/replay responses keyed by (item_id, model_id, prompt_variant)."""

    def __init__(self, runs_dir: Path | None = None) -> None:
        self._store: dict[tuple[str, str, str], Response] = {}
        if runs_dir is not None and runs_dir.exists():
            self.load_dir(runs_dir)

    def load_dir(self, runs_dir: Path) -> None:
        if not runs_dir.exists():
            return
        for resp_file in sorted(runs_dir.glob("*/responses.jsonl")):
            for resp in iter_jsonl(resp_file, model=Response):
                if resp.error is None:
                    self._store[(resp.item_id, resp.model_id, resp.prompt_variant)] = resp
        direct = runs_dir / "responses.jsonl"
        if direct.exists():
            for resp in iter_jsonl(direct, model=Response):
                if resp.error is None:
                    self._store[(resp.item_id, resp.model_id, resp.prompt_variant)] = resp

    def get(self, item_id: str, model_id: str, prompt_variant: str) -> Response | None:
        return self._store.get((item_id, model_id, prompt_variant))

    def __len__(self) -> int:
        return len(self._store)
