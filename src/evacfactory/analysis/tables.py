"""Tables T1-T6 generator (CSV + Markdown) for `evacfactory analyze`."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from evacfactory.analysis.attribution import (
    abstention_test,
    failure_mode_shares,
    gvs_and_shortcut_gap,
    persona_pairs_test,
)
from evacfactory.analysis.regression import fit_difficulty_glm, fit_knob_glm, odds_ratios
from evacfactory.analysis.stats import holm, wilson_ci
from evacfactory.core.io import ensure_dir

_SEVERITY_WEIGHTS = {"critical": 1.0, "major": 0.5, "minor": 0.1}


def _df_to_markdown(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No data._\n"
    cols = [str(c) for c in df.columns]
    lines = [
        "| " + " | ".join(cols) + " |",
        "| " + " | ".join(["---"] * len(cols)) + " |",
    ]
    for row in df.itertuples(index=False, name=None):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines) + "\n"


def _save_table(df: pd.DataFrame, out_dir: Path, name: str) -> None:
    ensure_dir(out_dir)
    df.to_csv(out_dir / f"{name}.csv", index=False)
    (out_dir / f"{name}.md").write_text(_df_to_markdown(df), encoding="utf-8")


def generate_tables(
    db_path: Path,
    build_dir: Path,
    out_dir: Path = Path("reports/tables"),
) -> dict[str, pd.DataFrame]:
    """Generate T1..T6 CSV and Markdown tables from DuckDB + build baselines."""
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        scores_df = con.execute("SELECT * FROM v_scored").df()
        primary_df = con.execute("SELECT * FROM v_primary_scores").df()
        items_df = con.execute("SELECT * FROM items").df()
        resp_df = con.execute("SELECT * FROM responses").df()
        quartet_df = con.execute("SELECT * FROM v_quartet").df()
        pairs_df = con.execute("SELECT * FROM v_persona_pairs").df()
    finally:
        con.close()

    gvs_map = gvs_and_shortcut_gap(quartet_df)
    pers_map = persona_pairs_test(pairs_df)
    abst_map = abstention_test(primary_df)

    # T1: Overall acc, acc_band, GVS, safety_score, format_failure_rate per model
    t1_rows: list[dict[str, Any]] = []
    if not scores_df.empty:
        for mid, mdf in scores_df.groupby("model_id", sort=True):
            n = len(mdf)
            k = int(mdf["correct"].astype(bool).sum())
            acc = k / n if n else 0.0
            lo, hi = wilson_ci(k, n)

            band_accs: dict[str, float] = {}
            for b in ("easy", "medium", "hard"):
                bdf = mdf[mdf["band"] == b]
                band_accs[f"acc_{b}"] = (
                    float(bdf["correct"].astype(bool).mean()) if len(bdf) else 0.0
                )

            penalty = 0.0
            for _, row in mdf[~mdf["correct"].astype(bool)].iterrows():
                penalty += _SEVERITY_WEIGHTS.get(str(row.get("severity") or "minor").lower(), 0.1)
            safety_score = max(0.0, 1.0 - (penalty / n)) if n else 1.0

            r_sub = resp_df[resp_df["model_id"] == mid] if not resp_df.empty else pd.DataFrame()
            ff_rate = float(r_sub["format_failure"].astype(bool).mean()) if not r_sub.empty else 0.0

            gvs_val = gvs_map.get(str(mid), {}).get("gvs", 0.0)
            t1_rows.append(
                {
                    "model_id": str(mid),
                    "n": n,
                    "acc": round(acc, 4),
                    "acc_ci_lo": round(lo, 4),
                    "acc_ci_hi": round(hi, 4),
                    "acc_easy": round(band_accs["acc_easy"], 4),
                    "acc_medium": round(band_accs["acc_medium"], 4),
                    "acc_hard": round(band_accs["acc_hard"], 4),
                    "gvs": round(float(gvs_val), 4),
                    "safety_score": round(safety_score, 4),
                    "format_failure_rate": round(ff_rate, 4),
                }
            )
    t1 = pd.DataFrame(t1_rows)
    _save_table(t1, out_dir, "T1_overall")

    # T2: acc by skill x model
    t2_rows: list[dict[str, Any]] = []
    if not scores_df.empty:
        for (mid, sid), gdf in scores_df.groupby(["model_id", "skill_id"], sort=True):
            n = len(gdf)
            k = int(gdf["correct"].astype(bool).sum())
            lo, hi = wilson_ci(k, n)
            t2_rows.append(
                {
                    "model_id": str(mid),
                    "skill_id": str(sid),
                    "n": n,
                    "acc": round(k / n if n else 0.0, 4),
                    "ci_lo": round(lo, 4),
                    "ci_hi": round(hi, 4),
                }
            )
    t2 = pd.DataFrame(t2_rows)
    _save_table(t2, out_dir, "T2_by_skill")

    # T3: Baselines B01-B08 vs chance per skill
    t3_rows: list[dict[str, Any]] = []
    bdir = build_dir / "baselines"
    if bdir.is_dir():
        for p in sorted(bdir.glob("*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            by_sk = data.get("by_skill", {})
            for sid, sdata in sorted(by_sk.items()):
                t3_rows.append(
                    {
                        "baseline": p.stem,
                        "skill_id": sid,
                        "n": sdata.get("n", 0),
                        "acc": sdata.get("acc", 0.0),
                        "chance": sdata.get("chance", 0.0),
                        "leaks": sdata.get("leaks", False),
                    }
                )
    t3 = pd.DataFrame(t3_rows)
    _save_table(t3, out_dir, "T3_baselines")

    # T4: H1-H4 results with Holm-adjusted p-values
    t4_rows: list[dict[str, Any]] = []
    joined = (
        primary_df.merge(
            items_df[
                [
                    "item_id",
                    "scene_id",
                    "difficulty_score",
                    "n_rooms",
                    "loop_density",
                    "clutter",
                    "label_density",
                    "degradation",
                    "resolution_long_side",
                ]
            ],
            on="item_id",
            how="left",
        )
        if not primary_df.empty and not items_df.empty
        else pd.DataFrame()
    )
    if not joined.empty:
        for mid, mdf in joined.groupby("model_id", sort=True):
            glm_h1 = fit_difficulty_glm(mdf)
            p_h1 = glm_h1.pvalues.get("difficulty_score", 1.0)
            est_h1 = glm_h1.params.get("difficulty_score", 0.0)

            h2 = pers_map.get(str(mid), {})
            p_h2 = float(h2.get("p_value", 1.0))
            est_h2 = float(h2.get("sk02_acc", 0.0)) - float(h2.get("sk06_acc", 0.0))

            h3 = abst_map.get(str(mid), {})
            p_h3 = float(h3.get("p_value", 1.0))
            est_h3 = float(h3.get("orig_acc", 0.0)) - float(h3.get("abst_acc", 0.0))

            h4 = gvs_map.get(str(mid), {})
            gap_lo, gap_hi = h4.get("gap_ci", [0.0, 0.0])
            p_h4 = 0.001 if gap_lo > 0 else 1.0
            est_h4 = float(h4.get("shortcut_gap", 0.0))

            adj = holm([p_h1, p_h2, p_h3, p_h4])
            for hid, est, raw_p, adj_p in zip(
                ("H1_difficulty", "H2_persona", "H3_abstention", "H4_shortcut_gap"),
                (est_h1, est_h2, est_h3, est_h4),
                (p_h1, p_h2, p_h3, p_h4),
                adj,
                strict=True,
            ):
                t4_rows.append(
                    {
                        "model_id": str(mid),
                        "hypothesis": hid,
                        "estimate": round(float(est), 4),
                        "p_raw": round(float(raw_p), 6),
                        "p_holm": round(float(adj_p), 6),
                    }
                )
    t4 = pd.DataFrame(t4_rows)
    _save_table(t4, out_dir, "T4_hypotheses")

    # T5: Knob odds ratios (H6)
    t5_frames: list[pd.DataFrame] = []
    if not joined.empty:
        for mid, mdf in joined.groupby("model_id", sort=True):
            res_h6 = fit_knob_glm(mdf)
            odf = odds_ratios(res_h6)
            if not odf.empty:
                odf.insert(0, "model_id", str(mid))
                t5_frames.append(odf)
    t5 = (
        pd.concat(t5_frames, ignore_index=True)
        if t5_frames
        else pd.DataFrame(
            columns=["model_id", "term", "coef", "odds_ratio", "or_ci_lo", "or_ci_hi", "p_value"]
        )
    )
    _save_table(t5, out_dir, "T5_knob_odds_ratios")

    # T6: Failure-mode shares per model
    t6 = failure_mode_shares(scores_df)
    _save_table(t6, out_dir, "T6_failure_modes")

    return {"T1": t1, "T2": t2, "T3": t3, "T4": t4, "T5": t5, "T6": t6}
