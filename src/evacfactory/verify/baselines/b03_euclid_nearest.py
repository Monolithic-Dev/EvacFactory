"""B03_euclid_nearest: Straight-line nearest exit baseline."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from evacfactory.analysis.stats import wilson_ci
from evacfactory.core.schemas import Item, SceneSpec
from evacfactory.families.evac.oracle.graph import euclid_nearest_exit


def answer(item: Item, scene: SceneSpec | None = None) -> str | None:
    """Return straight-line nearest exit from spec or cached shortcut."""
    if scene is not None:
        lbl = euclid_nearest_exit(scene)
        return f"Exit {lbl}" if lbl else None
    return item.shortcut.euclid_nearest


def evaluate(
    items: list[Item],
    scenes: dict[str, SceneSpec] | None = None,
) -> dict[str, Any]:
    """Evaluate B03 accuracy overall and per (skill_id, band) with Wilson CI."""
    correct_total = 0
    by_sb: dict[tuple[str, str], list[int]] = defaultdict(list)

    for it in items:
        sc = scenes.get(it.scene_id) if scenes else None
        pred = answer(it, sc)
        ok = int(
            pred is not None and str(pred).strip().casefold() == str(it.answer).strip().casefold()
        )
        correct_total += ok
        by_sb[(it.skill_id.value, it.difficulty.band.value)].append(ok)

    n = len(items)
    lo, hi = wilson_ci(correct_total, n)
    breakdown = []
    for (sid, band), vals in sorted(by_sb.items()):
        k, m = sum(vals), len(vals)
        blo, bhi = wilson_ci(k, m)
        breakdown.append(
            {
                "skill_id": sid,
                "band": band,
                "n": m,
                "acc": round(k / m, 4),
                "ci": [round(blo, 4), round(bhi, 4)],
            }
        )

    return {
        "baseline": "B03_euclid_nearest",
        "n": n,
        "overall": round(correct_total / n, 4) if n else 0.0,
        "ci": [round(lo, 4), round(hi, 4)],
        "by_skill_band": breakdown,
    }
