"""B01_blind: Language-only baseline via harness.runner.run_eval(..., baseline='blind')."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from evacfactory.harness.runner import RunSummary, run_eval


async def run_blind_baseline(
    build_dir: Path,
    model_id: str,
    *,
    sample: int = 300,
    prompt: Literal["p1", "p2", "p3"] = "p1",
    run_id: str = "b01_blind",
    **kwargs: Any,
) -> RunSummary:
    """Run B01 blind (no-image) evaluation."""
    return await run_eval(
        build_dir,
        [model_id],
        sample=sample,
        prompt=prompt,
        run_id=run_id,
        baseline="blind",
        **kwargs,
    )
