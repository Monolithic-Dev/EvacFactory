"""Validity Card JSON route."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

from fastapi import APIRouter, Depends, Request

from evacfactory.api.deps import require_token
from evacfactory.api.errors import not_found

router = APIRouter(tags=["card"], dependencies=[Depends(require_token)])


@router.get("/validity-card")
async def get_validity_card(request: Request) -> dict[str, Any]:
    reports_dir = request.app.state.reports_dir
    paths = (
        (reports_dir / "validity_card.json",)
        if reports_dir is not None
        else (Path("validity_card.json"), Path("reports/validity_card.json"))
    )
    for p in paths:
        if p.is_file():
            return cast(dict[str, Any], json.loads(p.read_text(encoding="utf-8")))
    raise not_found("validity_card.json not generated yet (run Phase 9 card)")
