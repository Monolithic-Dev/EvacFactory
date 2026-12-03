"""B04_majority_prior: Most common class per skill, plus first/last option priors."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from evacfactory.analysis.stats import wilson_ci
from evacfactory.core.schemas import Item


def evaluate(
    items: list[Item],
    train_items: list[Item] | None = None,
) -> dict[str, Any]:
    """Evaluate majority-class, first-option, and last-option baselines."""
    src = train_items if train_items is not None else items
    counts_by_skill: dict[str, Counter[str]] = defaultdict(Counter)
    for it in src:
        counts_by_skill[it.skill_id.value][str(it.answer)] += 1

    maj_class = {
        sid: cnt.most_common(1)[0][0] if cnt else "" for sid, cnt in counts_by_skill.items()
    }

    maj_ok = 0
    first_ok = 0
    last_ok = 0
    by_sb: dict[tuple[str, str], list[int]] = defaultdict(list)

    for it in items:
        gold = str(it.answer)
        ok_m = int(maj_class.get(it.skill_id.value, "") == gold)
        maj_ok += ok_m
        by_sb[(it.skill_id.value, it.difficulty.band.value)].append(ok_m)
        if it.options:
            first_ok += int(it.options[0] == gold)
            last_ok += int(it.options[-1] == gold)

    n = len(items)
    lo, hi = wilson_ci(maj_ok, n)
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
        "baseline": "B04_majority_prior",
        "n": n,
        "overall": round(maj_ok / n, 4) if n else 0.0,
        "ci": [round(lo, 4), round(hi, 4)],
        "first_option_acc": round(first_ok / n, 4) if n else 0.0,
        "last_option_acc": round(last_ok / n, 4) if n else 0.0,
        "majority_classes": maj_class,
        "by_skill_band": breakdown,
    }
