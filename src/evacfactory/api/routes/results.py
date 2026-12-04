"""Aggregated evaluation results summary route."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request

from evacfactory.api.deps import require_token, validate_id
from evacfactory.api.models import ResultsSummary

router = APIRouter(tags=["results"], dependencies=[Depends(require_token)])


@router.get("/results/summary", response_model=ResultsSummary)
async def get_results_summary(
    request: Request, run_id: str | None = Query(default=None)
) -> ResultsSummary:
    reports_dir = request.app.state.reports_dir or Path("reports")
    candidates: list[Path] = []
    if run_id:
        validate_id(run_id, "run_id")
        candidates.append(reports_dir / f"summary_{run_id}.json")
    else:
        candidates.append(reports_dir / "summary.json")
    for p in candidates:
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                return ResultsSummary.model_validate(data)
            except Exception:
                continue
    return ResultsSummary(models=[], by_skill_band=[], gvs={}, safety={})
