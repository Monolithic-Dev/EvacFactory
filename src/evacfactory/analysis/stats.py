"""Statistical confidence intervals and defect bounds (Wilson, Clopper-Pearson)."""

from __future__ import annotations

import math

from scipy.stats import beta, norm


def wilson_ci(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Return (lo, hi) Wilson score confidence interval for proportion k/n."""
    if n <= 0:
        return (0.0, 1.0)
    z = float(norm.ppf(1.0 - alpha / 2.0))
    p = k / float(n)
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def clopper_pearson_upper(d: int, n: int, alpha: float = 0.05) -> float:
    """Return exact one-sided (1 - alpha) upper bound on defect rate for d defects in n."""
    if n <= 0:
        return 1.0
    if d >= n:
        return 1.0
    return float(beta.ppf(1.0 - alpha, d + 1, n - d))
