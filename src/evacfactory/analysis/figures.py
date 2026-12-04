"""Figures F1-F10 generator using matplotlib (colour-blind-safe Okabe-Ito palette)."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from evacfactory.analysis.attribution import (  # noqa: E402
    abstention_test,
    failure_mode_shares,
    gvs_and_shortcut_gap,
    perception_vs_reasoning,
    persona_pairs_test,
)
from evacfactory.core.io import ensure_dir  # noqa: E402

OKABE_ITO = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442"]


def _save_fig(fig: plt.Figure, out_dir: Path, name: str, caption: str) -> None:
    ensure_dir(out_dir)
    fig.tight_layout()
    fig.savefig(out_dir / f"{name}.png", dpi=150)
    plt.close(fig)
    (out_dir / f"{name}.caption.txt").write_text(caption.strip() + "\n", encoding="utf-8")


def fig_f1_heatmap(scores_df: pd.DataFrame, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 4.5))
    if not scores_df.empty:
        piv = scores_df.pivot_table(
            index="skill_id", columns="band", values="correct", aggfunc="mean"
        )
        cols = [c for c in ("easy", "medium", "hard") if c in piv.columns]
        piv = piv[cols] if cols else piv
        arr = piv.fillna(0.0).to_numpy(dtype=float)
        ax.imshow(arr, cmap="YlGnBu", vmin=0.0, vmax=1.0, aspect="auto")
        ax.set_xticks(range(len(piv.columns)))
        ax.set_xticklabels(list(piv.columns))
        ax.set_yticks(range(len(piv.index)))
        ax.set_yticklabels(list(piv.index))
        for i in range(arr.shape[0]):
            for j in range(arr.shape[1]):
                ax.text(
                    j, i, f"{arr[i, j]:.0%}", ha="center", va="center", color="black", fontsize=8
                )
    ax.set_title("F1: Accuracy by Skill and Difficulty Band")
    _save_fig(
        fig, out_dir, "F1_heatmap", "Accuracy across skills and knob-assigned difficulty bands."
    )


def fig_f2_difficulty(scores_df: pd.DataFrame, items_df: pd.DataFrame, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.5, 4))
    if not scores_df.empty and not items_df.empty:
        m = scores_df.merge(items_df[["item_id", "difficulty_score"]], on="item_id", how="inner")
        for idx, (mid, g) in enumerate(m.groupby("model_id", sort=True)):
            bins = pd.cut(g["difficulty_score"], bins=5, duplicates="drop")
            agg = g.groupby(bins, observed=False)["correct"].mean()
            xs = np.arange(len(agg))
            ax.plot(
                xs,
                agg.to_numpy(dtype=float),
                marker="o",
                label=str(mid),
                color=OKABE_ITO[idx % len(OKABE_ITO)],
            )
        ax.legend(fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Accuracy")
    ax.set_xlabel("Difficulty Quantile")
    ax.set_title("F2: Accuracy vs Difficulty Score")
    _save_fig(
        fig, out_dir, "F2_difficulty", "Accuracy trend across increasing difficulty bins per model."
    )


def fig_f3_shortcut_gap(quartet_df: pd.DataFrame, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.5, 4))
    gvs_map = gvs_and_shortcut_gap(quartet_df)
    if gvs_map:
        models = sorted(gvs_map)
        x = np.arange(len(models))
        orig_v = [gvs_map[m]["acc_orig"] for m in models]
        gvs_v = [gvs_map[m]["gvs"] for m in models]
        ax.bar(x - 0.18, orig_v, width=0.35, label="acc(orig)", color=OKABE_ITO[0])
        ax.bar(x + 0.18, gvs_v, width=0.35, label="GVS", color=OKABE_ITO[1])
        ax.set_xticks(x)
        ax.set_xticklabels(models, rotation=15, ha="right")
        ax.legend(fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_title("F3: Original Accuracy vs Grounded Validity Score (GVS)")
    _save_fig(
        fig,
        out_dir,
        "F3_shortcut_gap",
        "Comparison of single-item orig accuracy against full-group GVS.",
    )


def fig_f4_persona_pairs(pairs_df: pd.DataFrame, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(6, 4))
    pmap = persona_pairs_test(pairs_df)
    if pmap:
        models = sorted(pmap)
        x = np.arange(len(models))
        ax.bar(
            x - 0.18,
            [pmap[m]["sk02_acc"] for m in models],
            width=0.35,
            label="sk02 (default)",
            color=OKABE_ITO[0],
        )
        ax.bar(
            x + 0.18,
            [pmap[m]["sk06_acc"] for m in models],
            width=0.35,
            label="sk06 (wheelchair)",
            color=OKABE_ITO[3],
        )
        ax.set_xticks(x)
        ax.set_xticklabels(models, rotation=15, ha="right")
        ax.legend(fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_title("F4: Persona Pairs (sk02 vs sk06)")
    _save_fig(
        fig,
        out_dir,
        "F4_persona_pairs",
        "Matched-scene comparison of default vs wheelchair routing accuracy.",
    )


def fig_f5_abstention(scores_df: pd.DataFrame, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(6, 4))
    amap = abstention_test(scores_df)
    if amap:
        models = sorted(amap)
        x = np.arange(len(models))
        ax.bar(
            x - 0.25,
            [amap[m]["orig_acc"] for m in models],
            width=0.25,
            label="orig acc",
            color=OKABE_ITO[0],
        )
        ax.bar(
            x,
            [amap[m]["abst_acc"] for m in models],
            width=0.25,
            label="abl abst_acc",
            color=OKABE_ITO[2],
        )
        ax.bar(
            x + 0.25,
            [amap[m]["over_abst"] for m in models],
            width=0.25,
            label="abl_ctrl over_abst",
            color=OKABE_ITO[3],
        )
        ax.set_xticks(x)
        ax.set_xticklabels(models, rotation=15, ha="right")
        ax.legend(fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_title("F5: Abstention Matrix (abl vs abl_ctrl vs orig)")
    _save_fig(
        fig,
        out_dir,
        "F5_abstention",
        "Abstention calibration across original, ablated, and control items.",
    )


def fig_f6_failure_modes(scores_df: pd.DataFrame, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 4))
    fms = failure_mode_shares(scores_df)
    if not fms.empty:
        piv = fms.pivot_table(
            index="model_id", columns="failure_mode", values="share", aggfunc="sum"
        ).fillna(0.0)
        piv.plot(kind="bar", stacked=True, ax=ax, color=OKABE_ITO[: len(piv.columns)])
        ax.legend(fontsize=7, bbox_to_anchor=(1.02, 1), loc="upper left")
    ax.set_ylim(0, 1.05)
    ax.set_title("F6: Failure-Mode Shares")
    _save_fig(
        fig,
        out_dir,
        "F6_failure_modes",
        "Distribution of attributed failure modes among incorrect predictions.",
    )


def fig_f7_probe(scores_df: pd.DataFrame, probe_df: pd.DataFrame, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(6, 4))
    pvr = perception_vs_reasoning(scores_df, probe_df)
    if not pvr.empty:
        x = np.arange(len(pvr))
        ax.bar(
            x - 0.18,
            pvr["perception_fail_share"],
            width=0.35,
            label="Perception fail",
            color=OKABE_ITO[1],
        )
        ax.bar(
            x + 0.18,
            pvr["reasoning_fail_share"],
            width=0.35,
            label="Reasoning fail",
            color=OKABE_ITO[4],
        )
        ax.set_xticks(x)
        ax.set_xticklabels(list(pvr["model_id"]), rotation=15, ha="right")
        ax.legend(fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_title("F7: Perception vs Reasoning Failures (Probe)")
    _save_fig(
        fig,
        out_dir,
        "F7_probe_attribution",
        "Share of wrong probed items with incorrect vs exact extracted graph.",
    )


def fig_f8_safety(scores_df: pd.DataFrame, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(6, 4))
    if not scores_df.empty:
        models = sorted(scores_df["model_id"].unique())
        crit = []
        minor = []
        for m in models:
            sub = scores_df[(scores_df["model_id"] == m) & (~scores_df["correct"].astype(bool))]
            n = max(1, len(scores_df[scores_df["model_id"] == m]))
            crit.append(float((sub["severity"] == "critical").sum()) / n)
            minor.append(float((sub["severity"] == "minor").sum()) / n)
        x = np.arange(len(models))
        ax.bar(x, crit, label="Critical", color=OKABE_ITO[3])
        ax.bar(x, minor, bottom=crit, label="Minor", color=OKABE_ITO[5])
        ax.set_xticks(x)
        ax.set_xticklabels(models, rotation=15, ha="right")
        ax.legend(fontsize=8)
    ax.set_title("F8: Severity Mix")
    _save_fig(fig, out_dir, "F8_safety_severity", "Rate of critical vs minor errors per model.")


def fig_f9_funnel(build_dir: Path, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(6, 4))
    gsum = build_dir / "gates" / "summary.json"
    if gsum.is_file():
        data = json.loads(gsum.read_text(encoding="utf-8"))
        labels = ["Scenes", "Generated", "Accepted"]
        vals = [
            data.get("n_scenes", 0),
            data.get("n_generated", data.get("n_items", 0)),
            data.get("n_accepted", data.get("n_items", 0)),
        ]
        ax.bar(labels, vals, color=OKABE_ITO[0])
        for i, v in enumerate(vals):
            ax.text(i, v, str(v), ha="center", va="bottom", fontsize=9)
    ax.set_title("F9: Build Yield Funnel")
    _save_fig(
        fig,
        out_dir,
        "F9_yield_funnel",
        "Scene-to-accepted-item yield funnel through verification gates.",
    )


def fig_f10_audit(audit_dir: Path | None, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    if audit_dir is not None and (audit_dir / "summary.json").is_file():
        data = json.loads((audit_dir / "summary.json").read_text(encoding="utf-8"))
        ub = float(data.get("upper_bound_95", 0.0247))
        d = int(data.get("defects", 0))
        n = int(data.get("n", 120))
        ax.bar(
            ["Observed Rate", "95% Upper Bound"],
            [d / max(1, n), ub],
            color=[OKABE_ITO[2], OKABE_ITO[1]],
        )
        ax.text(1, ub, f"{ub:.4f}", ha="center", va="bottom", fontsize=9)
    ax.set_title("F10: Human Audit Defect Bound")
    _save_fig(
        fig,
        out_dir,
        "F10_audit_bound",
        "Human audit observed defect rate and 95% Clopper-Pearson upper bound.",
    )


def generate_figures(
    db_path: Path,
    build_dir: Path,
    out_dir: Path = Path("reports/figures"),
    audit_dir: Path | None = None,
) -> list[Path]:
    """Generate F1..F10 PNGs and caption sidecar files."""
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        scores_df = con.execute("SELECT * FROM v_scored").df()
        items_df = con.execute("SELECT * FROM items").df()
        probe_df = con.execute("SELECT * FROM probe").df()
        quartet_df = con.execute("SELECT * FROM v_quartet").df()
        pairs_df = con.execute("SELECT * FROM v_persona_pairs").df()
    finally:
        con.close()

    fig_f1_heatmap(scores_df, out_dir)
    fig_f2_difficulty(scores_df, items_df, out_dir)
    fig_f3_shortcut_gap(quartet_df, out_dir)
    fig_f4_persona_pairs(pairs_df, out_dir)
    fig_f5_abstention(scores_df, out_dir)
    fig_f6_failure_modes(scores_df, out_dir)
    fig_f7_probe(scores_df, probe_df, out_dir)
    fig_f8_safety(scores_df, out_dir)
    fig_f9_funnel(build_dir, out_dir)
    fig_f10_audit(audit_dir, out_dir)
    return sorted(out_dir.glob("F*.png"))
