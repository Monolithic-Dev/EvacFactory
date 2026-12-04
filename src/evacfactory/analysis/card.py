"""Validity Card generator (VALIDITY_CARD.md, validity_card.json, and reports/summary_*.json)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

from evacfactory.analysis.attribution import gvs_and_shortcut_gap
from evacfactory.analysis.duck import build_duckdb
from evacfactory.analysis.stats import wilson_ci
from evacfactory.core.io import ensure_dir, iter_jsonl
from evacfactory.core.schemas import Item, Variant


@dataclass
class CardArtifact:
    json_path: Path
    md_path: Path
    data: dict[str, Any]


def build_card(
    build_dir: Path,
    run_dirs: list[Path],
    audit_dir: Path | None = None,
    *,
    out_md: Path = Path("VALIDITY_CARD.md"),
    out_json: Path = Path("validity_card.json"),
    reports_dir: Path = Path("reports"),
    second_family_build: Path | None = None,
) -> CardArtifact:
    """Assemble Validity Card JSON + Markdown and write API ResultsSummary JSONs."""
    ensure_dir(reports_dir)
    db_path = build_duckdb(build_dir, run_dirs, out=reports_dir / "analysis.duckdb")

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        scores_df = con.execute("SELECT * FROM v_scored").df()
        quartet_df = con.execute("SELECT * FROM v_quartet").df()
    finally:
        con.close()

    # Yield funnel
    gsum_path = build_dir / "gates" / "summary.json"
    yield_funnel = (
        json.loads(gsum_path.read_text(encoding="utf-8"))
        if gsum_path.is_file()
        else {"n_scenes": 0, "n_items": 0}
    )

    # Oracle 2 agreement from items.jsonl
    n_items = 0
    n_agree = 0
    n_orig = 0
    n_quartets = 0
    n_triples = 0
    by_group_vars: dict[str, set[str]] = {}
    items_path = build_dir / "items.jsonl"
    if items_path.is_file():
        for it in iter_jsonl(items_path, model=Item):
            n_items += 1
            if it.oracle.agree:
                n_agree += 1
            if it.variant == Variant.ORIG:
                n_orig += 1
            by_group_vars.setdefault(it.group_id, set()).add(it.variant.value)
        for vset in by_group_vars.values():
            if {"orig", "flip", "dist", "abl", "abl_ctrl"}.issubset(vset):
                n_quartets += 1
            elif vset == {"orig", "flip", "dist"}:
                n_triples += 1

    # Baselines
    baselines: dict[str, Any] = {}
    bdir = build_dir / "baselines"
    if bdir.is_dir():
        for p in sorted(bdir.glob("*.json")):
            try:
                baselines[p.stem] = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue

    # Human audit
    human_audit: dict[str, Any] = {
        "n": 0,
        "defects": 0,
        "upper_bound_95": 1.0,
        "fleiss_kappa": 0.0,
    }
    if audit_dir is not None and (audit_dir / "summary.json").is_file():
        human_audit = json.loads((audit_dir / "summary.json").read_text(encoding="utf-8"))

    # Model rows + ResultsSummary for API
    gvs_map = gvs_and_shortcut_gap(quartet_df)
    models_list = sorted(scores_df["model_id"].unique().tolist()) if not scores_df.empty else []
    model_rows: list[dict[str, Any]] = []
    by_skill_band: list[dict[str, Any]] = []
    safety_map: dict[str, dict[str, Any]] = {}

    if not scores_df.empty:
        for mid in models_list:
            mdf = scores_df[scores_df["model_id"] == mid]
            n = len(mdf)
            k = int(mdf["correct"].astype(bool).sum())
            lo, hi = wilson_ci(k, n)
            crit_rate = float(
                (~mdf["correct"].astype(bool) & (mdf["severity"] == "critical")).sum()
            ) / max(1, n)
            safety_map[mid] = {"critical_rate": round(crit_rate, 4)}
            model_rows.append(
                {
                    "model_id": mid,
                    "n": n,
                    "acc": round(k / n if n else 0.0, 4),
                    "ci": [round(lo, 4), round(hi, 4)],
                    "gvs": round(float(gvs_map.get(mid, {}).get("gvs", 0.0)), 4),
                    "critical_rate": round(crit_rate, 4),
                }
            )
            for (sid, band), gdf in mdf.groupby(["skill_id", "band"], sort=True):
                gn = len(gdf)
                gk = int(gdf["correct"].astype(bool).sum())
                glo, ghi = wilson_ci(gk, gn)
                by_skill_band.append(
                    {
                        "model_id": mid,
                        "skill_id": str(sid),
                        "band": str(band),
                        "n": gn,
                        "acc": round(gk / gn if gn else 0.0, 4),
                        "ci": [round(glo, 4), round(ghi, 4)],
                    }
                )

    config_path = build_dir / "build_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}
    commands = {
        "build": (
            f"uv run evacfactory build --family {config.get('family', 'evac')} "
            f"--seed {config.get('base_seed', 7)} --n {config.get('n', 400)} "
            f"--tier {config.get('tier', 1)} --out {build_dir}"
        ),
        "verify": f"uv run evacfactory verify --build {build_dir} --strict",
        "analyze": f"uv run evacfactory analyze --build {build_dir} --runs {','.join(str(r) for r in run_dirs) or 'data/runs/r001'} --plan ANALYSIS_PLAN.md --out {reports_dir}",
        "card": f"uv run evacfactory card --build {build_dir} --runs {','.join(str(r) for r in run_dirs) or 'data/runs/r001'} --out {out_md} --reports {reports_dir}",
    }

    card_data: dict[str, Any] = {
        "build_dir": str(build_dir),
        "yield_funnel": yield_funnel,
        "oracle2": {
            "n_items": n_items,
            "n_agree": n_agree,
            "agreement_rate": round(n_agree / n_items if n_items else 1.0, 4),
        },
        "baselines": baselines,
        "human_audit": human_audit,
        "variation": {"n_orig": n_orig, "n_items": n_items},
        "quartets": {"n_quartets": n_quartets, "n_triples": n_triples},
        "models": model_rows,
        "findings": [],
        "commands": commands,
    }

    sf_dir = second_family_build or (
        Path("data/builds/b0008-g0") if Path("data/builds/b0008-g0/items.jsonl").is_file() else None
    )
    if sf_dir is not None and (sf_dir / "items.jsonl").is_file():
        sf_items = list(iter_jsonl(sf_dir / "items.jsonl", model=Item))
        card_data["second_family"] = {
            "family": "gauge",
            "conformance": True,
            "n_items": len(sf_items),
            "oracle2_status": (
                "verified"
                if sf_items
                and all(it.oracle.agree and it.oracle.o2_answer is not None for it in sf_items)
                else "not_verified"
            ),
        }
    else:
        card_data["second_family"] = {
            "family": "gauge",
            "conformance": True,
            "n_items": 0,
            "oracle2_status": "no_build",
        }

    out_json.write_text(json.dumps(card_data, indent=2, sort_keys=True), encoding="utf-8")

    # Write API ResultsSummary
    summary_payload = {
        "models": models_list,
        "by_skill_band": by_skill_band,
        "gvs": gvs_map,
        "safety": safety_map,
    }
    (reports_dir / "summary.json").write_text(
        json.dumps(summary_payload, indent=2), encoding="utf-8"
    )
    for rdir in run_dirs:
        (reports_dir / f"summary_{rdir.name}.json").write_text(
            json.dumps(summary_payload, indent=2), encoding="utf-8"
        )

    md_lines = [
        "# EvacFactory Validity Card",
        "",
        f"- **Build:** `{build_dir}` ({n_items} items; {n_quartets} quartets, {n_triples} triples)",
        f"- **Oracle 2 agreement:** {card_data['oracle2']['agreement_rate']:.1%} ({n_agree}/{n_items})",
        f"- **Human audit:** n={human_audit.get('n', 0)}, defects={human_audit.get('defects', 0)}, 95% upper bound={human_audit.get('upper_bound_95', 1.0):.4f}, Fleiss κ={human_audit.get('fleiss_kappa', 0.0):.3f}",
        "",
        "## Model Performance",
        "",
        "| Model | n | Acc | GVS | Critical Error Rate |",
        "|---|---:|---:|---:|---:|",
    ]
    for mr in model_rows:
        md_lines.append(
            f"| {mr['model_id']} | {mr['n']} | {mr['acc']:.1%} | {mr['gvs']:.1%} | {mr['critical_rate']:.1%} |"
        )
    md_lines.extend(["", "## Reproducibility Commands", ""])
    for k, cmd in commands.items():
        md_lines.append(f"- `{k}`: `{cmd}`")

    out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return CardArtifact(json_path=out_json, md_path=out_md, data=card_data)
