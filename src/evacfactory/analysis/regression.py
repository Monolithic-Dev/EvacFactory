"""Binomial GLM regression with cluster-robust SEs by scene_id (H1 & H6)."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm


@dataclass
class GLMResult:
    params: dict[str, float]
    pvalues: dict[str, float]
    conf_int: dict[str, tuple[float, float]]
    odds_ratios_df: pd.DataFrame
    n_obs: int
    converged: bool


def _empty_glm(n_obs: int = 0) -> GLMResult:
    return GLMResult(
        params={},
        pvalues={},
        conf_int={},
        odds_ratios_df=pd.DataFrame(
            columns=["term", "coef", "odds_ratio", "or_ci_lo", "or_ci_hi", "p_value"]
        ),
        n_obs=n_obs,
        converged=False,
    )


def _fit_binomial_glm(
    df: pd.DataFrame,
    predictors: list[str],
    *,
    cluster_col: str = "scene_id",
) -> GLMResult:
    usable = [c for c in predictors if c in df.columns and df[c].nunique(dropna=True) > 1]
    if df.empty or not usable or "correct" not in df.columns:
        return _empty_glm(len(df))

    sub = df[["correct", *usable, *([cluster_col] if cluster_col in df.columns else [])]].dropna()
    if len(sub) < 5 or sub["correct"].nunique() < 2:
        return _empty_glm(len(sub))

    y = sub["correct"].astype(float)
    X = sm.add_constant(sub[usable].astype(float), has_constant="add")

    try:
        model = sm.GLM(y, X, family=sm.families.Binomial())
        if cluster_col in sub.columns and sub[cluster_col].nunique() >= 2:
            res = model.fit(cov_type="cluster", cov_kwds={"groups": sub[cluster_col]})
        else:
            res = model.fit()
    except Exception:
        return _empty_glm(len(sub))

    ci = res.conf_int()
    params = {k: float(v) for k, v in res.params.items()}
    pvalues = {k: float(v) for k, v in res.pvalues.items()}
    conf_int = {k: (float(ci.loc[k, 0]), float(ci.loc[k, 1])) for k in res.params.index}

    rows = []
    for k in res.params.index:
        c = params[k]
        lo, hi = conf_int[k]
        rows.append(
            {
                "term": k,
                "coef": c,
                "odds_ratio": math.exp(max(-20.0, min(20.0, c))),
                "or_ci_lo": math.exp(max(-20.0, min(20.0, lo))),
                "or_ci_hi": math.exp(max(-20.0, min(20.0, hi))),
                "p_value": pvalues[k],
            }
        )

    return GLMResult(
        params=params,
        pvalues=pvalues,
        conf_int=conf_int,
        odds_ratios_df=pd.DataFrame(rows),
        n_obs=len(sub),
        converged=bool(getattr(res, "converged", True)),
    )


def fit_difficulty_glm(df: pd.DataFrame) -> GLMResult:
    """H1: Binomial GLM `correct ~ difficulty_score` with cluster-robust SEs by scene_id."""
    return _fit_binomial_glm(df, ["difficulty_score"], cluster_col="scene_id")


def fit_knob_glm(df: pd.DataFrame) -> GLMResult:
    """H6: Exploratory Binomial GLM across scene/render knobs."""
    knobs = [
        "n_rooms",
        "loop_density",
        "clutter",
        "label_density",
        "degradation",
        "resolution_long_side",
    ]
    return _fit_binomial_glm(df, knobs, cluster_col="scene_id")


def odds_ratios(result: GLMResult) -> pd.DataFrame:
    """Return odds-ratio table from a fitted GLMResult."""
    _ = np.nan
    return result.odds_ratios_df.copy()
