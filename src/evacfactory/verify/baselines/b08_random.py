"""B08_random: Analytic uniform chance and seeded random baseline."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np

from evacfactory.analysis.stats import wilson_ci
from evacfactory.core.schemas import Item


def expected_accuracy(items: list[Item]) -> float:
    """Compute analytic expected accuracy under uniform choice over `item.options`."""
    if not items:
        return 0.0
    probs = [1.0 / len(it.options) if it.options else 0.0 for it in items]
    return float(sum(probs) / len(items))


def evaluate(items: list[Item], seed: int = 42) -> dict[str, Any]:
    """Evaluate seeded uniform random baseline and analytic chance."""
    rng = np.random.default_rng(seed)
    correct_total = 0
    by_sb: dict[tuple[str, str], list[int]] = defaultdict(list)

    for it in items:
        ok = 0
        if it.options:
            pick = it.options[int(rng.integers(0, len(it.options)))]
            ok = int(pick == it.answer)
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
        "baseline": "B08_random",
        "n": n,
        "overall": round(correct_total / n, 4) if n else 0.0,
        "expected_analytic": round(expected_accuracy(items), 4),
        "ci": [round(lo, 4), round(hi, 4)],
        "by_skill_band": breakdown,
    }
