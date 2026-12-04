"""Tests for Phase 9 statistical utilities (T-ANA-01)."""

from __future__ import annotations

import math

from evacfactory.analysis.stats import (
    bootstrap_ci,
    clopper_pearson_upper,
    fleiss_kappa,
    holm,
    mcnemar_exact,
    wilson_ci,
)


def test_wilson_known_values() -> None:
    lo, hi = wilson_ci(50, 100)
    assert 0.39 < lo < 0.41
    assert 0.59 < hi < 0.61
    assert wilson_ci(0, 0) == (0.0, 1.0)


def test_clopper_pearson_zero_of_120_is_0_0247() -> None:
    ub = clopper_pearson_upper(0, 120, alpha=0.05)
    assert math.isclose(ub, 0.024695, abs_tol=1e-4)


def test_holm_monotone() -> None:
    raw = [0.001, 0.04, 0.02, 0.50]
    adj = holm(raw)
    assert adj[0] == 0.004
    assert adj[2] == 0.06
    assert adj[1] == 0.08
    assert adj[3] == 0.50
    for a, r in zip(adj, raw, strict=True):
        assert a >= r


def test_mcnemar_exact_known() -> None:
    p_sym = mcnemar_exact(5, 5)
    assert math.isclose(p_sym, 1.0, abs_tol=1e-6)
    p_skew = mcnemar_exact(20, 2, alternative="greater")
    assert p_skew < 0.001


def test_bootstrap_and_fleiss() -> None:
    pt, lo, hi = bootstrap_ci([1.0, 1.0, 0.0, 1.0, 0.0], n=500, seed=20261202)
    assert 0.0 <= lo <= pt <= hi <= 1.0
    k = fleiss_kappa([[0, 3], [3, 0], [0, 3]])
    assert math.isclose(k, 1.0, abs_tol=1e-6)
