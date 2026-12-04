"""Failure-mode attribution, probe 2x2, persona pairs (H2), abstention (H3), and GVS (H4)."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

import numpy as np
import pandas as pd

from evacfactory.analysis.stats import bootstrap_ci, mcnemar_exact, wilson_ci


def failure_mode_shares(df: pd.DataFrame) -> pd.DataFrame:
    """Compute failure-mode counts and shares among incorrect items per model."""
    if df.empty:
        return pd.DataFrame(
            columns=["model_id", "failure_mode", "count", "n_wrong", "share", "ci_lo", "ci_hi"]
        )

    rows: list[dict[str, Any]] = []
    for mid, mdf in df.groupby("model_id", sort=True):
        wrong = mdf[~mdf["correct"].astype(bool)]
        n_wrong = len(wrong)
        counts: Counter[str] = Counter()
        for raw in wrong["failure_modes_json"].fillna("[]"):
            try:
                fms = json.loads(raw) if isinstance(raw, str) else list(raw)
            except Exception:
                fms = []
            if not fms:
                counts["FM_UNATTRIBUTED"] += 1
            else:
                for fm in fms:
                    counts[str(fm)] += 1
        for fm, k in sorted(counts.items()):
            lo, hi = wilson_ci(k, n_wrong)
            rows.append(
                {
                    "model_id": str(mid),
                    "failure_mode": fm,
                    "count": k,
                    "n_wrong": n_wrong,
                    "share": (k / n_wrong) if n_wrong else 0.0,
                    "ci_lo": lo,
                    "ci_hi": hi,
                }
            )
    return pd.DataFrame(rows)


def perception_vs_reasoning(scores_df: pd.DataFrame, probe_df: pd.DataFrame) -> pd.DataFrame:
    """2x2 breakdown per model: task correctness vs probe `graph_exact`."""
    cols = [
        "model_id",
        "n",
        "correct_graph_ok",
        "correct_graph_bad",
        "wrong_graph_ok",
        "wrong_graph_bad",
        "perception_fail_share",
        "reasoning_fail_share",
    ]
    if scores_df.empty or probe_df.empty:
        return pd.DataFrame(columns=cols)

    merged = scores_df.merge(
        probe_df[["item_id", "model_id", "graph_exact", "edge_f1"]],
        on=["item_id", "model_id"],
        how="inner",
    )
    if merged.empty:
        return pd.DataFrame(columns=cols)

    rows: list[dict[str, Any]] = []
    for mid, mdf in merged.groupby("model_id", sort=True):
        corr = mdf["correct"].astype(bool)
        gok = mdf["graph_exact"].astype(bool)
        c_ok = int((corr & gok).sum())
        c_bad = int((corr & ~gok).sum())
        w_ok = int((~corr & gok).sum())
        w_bad = int((~corr & ~gok).sum())
        n_wrong = w_ok + w_bad
        rows.append(
            {
                "model_id": str(mid),
                "n": len(mdf),
                "correct_graph_ok": c_ok,
                "correct_graph_bad": c_bad,
                "wrong_graph_ok": w_ok,
                "wrong_graph_bad": w_bad,
                "perception_fail_share": (w_bad / n_wrong) if n_wrong else 0.0,
                "reasoning_fail_share": (w_ok / n_wrong) if n_wrong else 0.0,
            }
        )
    return pd.DataFrame(rows)


def persona_pairs_test(pairs_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """H2: McNemar exact test on matched sk02 (default) vs sk06 (wheelchair) scene pairs."""
    out: dict[str, dict[str, Any]] = {}
    if pairs_df.empty:
        return out
    for mid, mdf in pairs_df.groupby("model_id", sort=True):
        s2 = mdf["sk02_correct"].astype(bool)
        s6 = mdf["sk06_correct"].astype(bool)
        b = int((s2 & ~s6).sum())  # sk02 right, sk06 wrong
        c = int((~s2 & s6).sum())  # sk02 wrong, sk06 right
        n = len(mdf)
        pval = mcnemar_exact(b, c, alternative="greater")
        out[str(mid)] = {
            "n": n,
            "sk02_acc": float(s2.mean()) if n else 0.0,
            "sk06_acc": float(s6.mean()) if n else 0.0,
            "b": b,
            "c": c,
            "p_value": pval,
        }
    return out


def abstention_test(scores_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """H3: Paired McNemar on abl vs orig pairs + over-abstention rate on abl_ctrl."""
    out: dict[str, dict[str, Any]] = {}
    if scores_df.empty:
        return out
    for mid, mdf in scores_df.groupby("model_id", sort=True):
        orig = mdf[mdf["variant"] == "orig"][["group_id", "correct"]].rename(
            columns={"correct": "orig_correct"}
        )
        abl = mdf[mdf["variant"] == "abl"][["group_id", "correct", "abstained"]].rename(
            columns={"correct": "abl_correct"}
        )
        ctrl = mdf[mdf["variant"] == "abl_ctrl"]
        paired = orig.merge(abl, on="group_id", how="inner")
        if not paired.empty:
            oc = paired["orig_correct"].astype(bool)
            ac = paired["abl_correct"].astype(bool)
            b = int((oc & ~ac).sum())
            c = int((~oc & ac).sum())
            pval = mcnemar_exact(b, c, alternative="greater")
            orig_acc = float(oc.mean())
            abst_acc = float(ac.mean())
        else:
            b = c = 0
            pval = 1.0
            orig_acc = 0.0
            abst_acc = float(abl["correct"].astype(bool).mean()) if not abl.empty else 0.0

        over_abst = float(ctrl["abstained"].astype(bool).mean()) if not ctrl.empty else 0.0
        out[str(mid)] = {
            "n_pairs": len(paired),
            "orig_acc": orig_acc,
            "abst_acc": abst_acc,
            "over_abst": over_abst,
            "b": b,
            "c": c,
            "p_value": pval,
        }
    return out


def gvs_and_shortcut_gap(
    quartet_df: pd.DataFrame,
    *,
    seed: int = 20261202,
) -> dict[str, dict[str, Any]]:
    """H4: Compute GVS (quartets & triples separately) and shortcut_gap = acc(orig) - GVS."""
    out: dict[str, dict[str, Any]] = {}
    if quartet_df.empty:
        return out

    for mid, mdf in quartet_df.groupby("model_id", sort=True):
        complete = mdf[mdf["group_kind"].isin(["quartet", "triple"])]
        if complete.empty:
            out[str(mid)] = {
                "n_groups": 0,
                "n_quartets": 0,
                "n_triples": 0,
                "gvs": 0.0,
                "gvs_ci": [0.0, 0.0],
                "gvs_quartet": None,
                "gvs_triple": None,
                "acc_orig": 0.0,
                "shortcut_gap": 0.0,
                "gap_ci": [0.0, 0.0],
            }
            continue

        all_ok = complete["all_correct"].astype(float).to_numpy()
        orig_ok = complete["orig_correct"].fillna(0).astype(float).to_numpy()
        diffs = orig_ok - all_ok

        gvs_pt, gvs_lo, gvs_hi = bootstrap_ci(all_ok, np.mean, n=2000, seed=seed)
        gap_pt, gap_lo, gap_hi = bootstrap_ci(diffs, np.mean, n=2000, seed=seed)

        q_rows = complete[complete["group_kind"] == "quartet"]
        t_rows = complete[complete["group_kind"] == "triple"]

        out[str(mid)] = {
            "n_groups": len(complete),
            "n_quartets": len(q_rows),
            "n_triples": len(t_rows),
            "gvs": gvs_pt,
            "gvs_ci": [gvs_lo, gvs_hi],
            "gvs_quartet": float(q_rows["all_correct"].astype(float).mean())
            if not q_rows.empty
            else None,
            "gvs_triple": float(t_rows["all_correct"].astype(float).mean())
            if not t_rows.empty
            else None,
            "acc_orig": float(orig_ok.mean()),
            "shortcut_gap": gap_pt,
            "gap_ci": [gap_lo, gap_hi],
        }
    return out
