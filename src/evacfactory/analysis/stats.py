"""Statistical confidence intervals, exact tests, Holm correction, bootstrap, and agreement."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

import numpy as np
from scipy.stats import beta, binomtest, chisquare, norm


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


def mcnemar_exact(b: int, c: int, *, alternative: str = "two-sided") -> float:
    """Exact McNemar p-value from discordant cell counts (b, c)."""
    total = b + c
    if total <= 0:
        return 1.0
    res = binomtest(b, n=total, p=0.5, alternative=alternative)
    return float(res.pvalue)


def holm(pvals: Sequence[float]) -> list[float]:
    """Holm-Bonferroni step-down adjusted p-values preserving original order."""
    m = len(pvals)
    if m == 0:
        return []
    indexed = sorted(enumerate(pvals), key=lambda x: x[1])
    adjusted = [0.0] * m
    running_max = 0.0
    for rank, (orig_idx, p) in enumerate(indexed):
        val = min(1.0, max(running_max, (m - rank) * float(p)))
        running_max = val
        adjusted[orig_idx] = val
    return adjusted


def bootstrap_ci(
    values: Sequence[float] | np.ndarray,
    stat: Callable[[np.ndarray], float] = np.mean,
    *,
    n: int = 2000,
    seed: int = 20261202,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Return (point_estimate, lo, hi) percentile bootstrap CI with fixed seed."""
    arr = np.asarray(values, dtype=float)
    if len(arr) == 0:
        return (0.0, 0.0, 0.0)
    point = float(stat(arr))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n, len(arr)))
    samples = arr[idx]
    boots = np.array([float(stat(row)) for row in samples], dtype=float)
    lo = float(np.quantile(boots, alpha / 2.0))
    hi = float(np.quantile(boots, 1.0 - alpha / 2.0))
    return (point, lo, hi)


def fleiss_kappa(ratings: Sequence[Sequence[int]]) -> float:
    """Compute Fleiss' kappa for an (N items x K categories) count matrix."""
    mat = np.asarray(ratings, dtype=float)
    if mat.ndim != 2 or mat.shape[0] == 0 or mat.shape[1] < 2:
        return 0.0
    row_sums = mat.sum(axis=1)
    if np.any(row_sums <= 1):
        return 0.0
    n_raters = float(row_sums[0])
    n_items = float(mat.shape[0])
    p_j = mat.sum(axis=0) / (n_items * n_raters)
    p_e = float(np.sum(p_j * p_j))
    p_i = (np.sum(mat * mat, axis=1) - n_raters) / (n_raters * (n_raters - 1.0))
    p_bar = float(np.mean(p_i))
    if abs(1.0 - p_e) < 1e-12:
        return 1.0 if abs(p_bar - 1.0) < 1e-12 else 0.0
    return (p_bar - p_e) / (1.0 - p_e)


def chisquare_uniform(counts: Sequence[int]) -> float:
    """Chi-square goodness-of-fit p-value against a uniform distribution."""
    arr = np.asarray(counts, dtype=float)
    if len(arr) < 2 or float(arr.sum()) <= 0:
        return 1.0
    _stat, pval = chisquare(arr)
    return float(pval)
