"""Response scoring and sorted Parquet export."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

import evacfactory.families  # noqa: F401
from evacfactory.core.constants import ANS_CBD
from evacfactory.core.io import ensure_dir
from evacfactory.core.plugin import get_plugin
from evacfactory.core.schemas import Family, Gold, Item, Response, SceneSpec, Score, Severity
from evacfactory.families.gauge.schemas import GaugeScene

logger = logging.getLogger(__name__)


def score_response(
    item: Item,
    scene: SceneSpec | GaugeScene | None,
    response: Response,
) -> Score:
    """Score one Response against `item` using the family Skill.score."""
    if not response.parse_ok or response.parsed is None or "answer" not in response.parsed:
        return Score(
            run_id=response.run_id,
            item_id=item.item_id,
            model_id=response.model_id,
            prompt_variant=response.prompt_variant,
            correct=False,
            score_value=0.0,
            severity=Severity.MINOR,
            failure_modes=[],
            abstained=False,
            confidence=None,
            skill_id=item.skill_id,
            variant=item.variant,
            band=item.difficulty.band,
            persona=item.persona,
            group_id=item.group_id,
        )

    pred = response.parsed["answer"]
    conf = response.parsed.get("confidence")
    abstained = isinstance(pred, str) and pred.strip().casefold() == ANS_CBD.casefold()

    plugin = get_plugin(item.family.value)
    skill = next((s for s in plugin.skills() if s.skill_id == item.skill_id), None)
    gold = Gold(answer=item.answer, answer_aux=item.answer_aux, evidence=item.evidence)

    if skill is not None:
        correct, score_val, sev = skill.score(gold, pred, scene)
    else:
        correct = str(pred).strip().casefold() == str(item.answer).strip().casefold()
        score_val = 1.0 if correct else 0.0
        sev = None if correct else Severity.MINOR

    failure_modes: list[str] = []
    if not correct and item.family == Family.EVAC and not isinstance(scene, GaugeScene):
        try:
            from evacfactory.families.evac.oracle.faulty_worlds import attribute  # type: ignore[import-not-found]

            failure_modes = attribute(item, scene, pred)
        except ImportError:
            logger.debug("oracle/faulty_worlds not available yet; using FM_UNKNOWN")
            failure_modes = ["FM_UNKNOWN"]

    return Score(
        run_id=response.run_id,
        item_id=item.item_id,
        model_id=response.model_id,
        prompt_variant=response.prompt_variant,
        correct=correct,
        score_value=score_val,
        severity=sev,
        failure_modes=failure_modes,
        abstained=abstained,
        confidence=float(conf) if isinstance(conf, (int, float)) else None,
        skill_id=item.skill_id,
        variant=item.variant,
        band=item.difficulty.band,
        persona=item.persona,
        group_id=item.group_id,
    )


def write_scores(scores: list[Score], path: Path) -> Path:
    """Write `scores` to Parquet sorted by `(skill_id, band, item_id)`."""
    ensure_dir(path.parent)
    rows = [s.model_dump(mode="json") for s in scores]
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values(["skill_id", "band", "item_id"]).reset_index(drop=True)
    df.to_parquet(path, index=False)
    return path
