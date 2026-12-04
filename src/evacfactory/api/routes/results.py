"""Aggregated evaluation results summary route."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, Query

from evacfactory.api.deps import require_token, validate_id
from evacfactory.api.models import ResultsSummary

router = APIRouter(tags=["results"], dependencies=[Depends(require_token)])


@router.get("/results/summary", response_model=ResultsSummary)
async def get_results_summary(run_id: str | None = Query(default=None)) -> ResultsSummary:
    candidates: list[Path] = []
    if run_id:
        validate_id(run_id, "run_id")
        candidates.append(Path(f"reports/summary_{run_id}.json"))
    candidates.extend(
        [
            Path("reports/summary.json"),
            Path("tests/fixtures/results_sample.json"),
        ]
    )
    for p in candidates:
        if p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                parsed = ResultsSummary.model_validate(data)
                if parsed.models or parsed.by_skill_band:
                    return parsed
            except Exception:
                continue
    return ResultsSummary(models=[], by_skill_band=[], gvs={}, safety={})
