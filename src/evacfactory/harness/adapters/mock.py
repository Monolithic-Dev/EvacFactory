"""Deterministic MockAdapter for offline tests and evaluation pipeline verification."""

from __future__ import annotations

import json
import re
from typing import Any, Literal

import numpy as np

from evacfactory.core.constants import ANS_CBD
from evacfactory.core.schemas import Item
from evacfactory.harness.adapters.base import AdapterResult, ModelAdapter

_ITEM_HINT_RE = re.compile(r"\[\[item:([a-z0-9_\-]+)\]\]")

MockProfile = Literal["perfect", "euclid", "first_option", "random", "abstainer"]


class MockAdapter(ModelAdapter):
    """Deterministic fake ModelAdapter driven by an item lookup and profile."""

    provider: str = "mock"

    def __init__(
        self,
        model_id: str = "mock-perfect",
        profile: MockProfile = "perfect",
        item_lookup: dict[str, Item] | None = None,
        seed: int = 42,
    ) -> None:
        self.model_id = model_id
        self.profile = profile
        self.item_lookup = item_lookup or {}
        self.rng = np.random.default_rng(seed)
        self.calls: int = 0

    def _pick_answer(self, item: Item | None) -> Any:
        if self.profile == "abstainer":
            return ANS_CBD
        if item is None:
            return ANS_CBD
        if self.profile == "perfect":
            return item.answer
        if self.profile == "euclid":
            if item.shortcut.euclid_nearest is not None:
                return item.shortcut.euclid_nearest
            return item.options[0] if item.options else item.answer
        if self.profile == "first_option":
            return item.options[0] if item.options else item.answer
        # random
        if item.options:
            return item.options[int(self.rng.integers(0, len(item.options)))]
        return item.answer

    async def answer(
        self,
        *,
        system: str,
        user_text: str,
        image_png: bytes,
        max_tokens: int,
        temperature: float = 0.0,
        json_schema: dict[str, Any] | None = None,
    ) -> AdapterResult:
        _ = (system, image_png, max_tokens, temperature, json_schema)
        self.calls += 1
        m = _ITEM_HINT_RE.search(user_text)
        item = self.item_lookup.get(m.group(1)) if m else None
        ans = self._pick_answer(item)
        payload = json.dumps({"answer": ans, "confidence": 0.9})
        return AdapterResult(
            raw_text=payload,
            input_tokens=1200,
            output_tokens=24,
            latency_ms=5,
            finish_reason="stop",
            error=None,
        )
