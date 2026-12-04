"""Model registry & replay availability route."""

from __future__ import annotations

import os
from collections import Counter
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends

from evacfactory.api.deps import get_app_mode, get_replay, require_token
from evacfactory.api.models import ModelInfo
from evacfactory.core.config import load_models_config
from evacfactory.harness.replay import ReplayStore

router = APIRouter(tags=["models"], dependencies=[Depends(require_token)])

_PROVIDER_KEY = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "google": "GOOGLE_API_KEY",
    "openai_compat": "OPENAI_COMPAT_API_KEY",
}


@router.get("/models", response_model=list[ModelInfo])
async def list_models(
    replay_store: ReplayStore = Depends(get_replay),
    mode: Literal["live", "replay"] = Depends(get_app_mode),
) -> list[ModelInfo]:
    counts: Counter[str] = Counter()
    for _iid, mid, _pv in replay_store._store:
        counts[mid] += 1

    out: list[ModelInfo] = []
    seen: set[str] = set()
    try:
        cfg = load_models_config(Path("configs/models.yaml"))
        for m in cfg.models:
            env_var = _PROVIDER_KEY.get(m.provider, "")
            is_live = mode == "live" and bool(env_var and os.getenv(env_var, "").strip())
            out.append(
                ModelInfo(
                    model_id=m.id,
                    provider=m.provider,
                    live=is_live,
                    replay_items=counts.get(m.id, 0),
                )
            )
            seen.add(m.id)
    except Exception:
        pass
    for mid, cnt in sorted(counts.items()):
        if mid not in seen:
            out.append(ModelInfo(model_id=mid, provider="replay", live=False, replay_items=cnt))
    return out
