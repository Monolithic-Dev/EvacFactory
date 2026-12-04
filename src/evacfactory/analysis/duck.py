"""DuckDB analytics database builder (docs/data-model.md §5)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from evacfactory.core.io import ensure_dir, iter_jsonl
from evacfactory.core.schemas import Item, Rejection, Response, Score


def _load_scores(run_dir: Path) -> list[dict[str, Any]]:
    pq = run_dir / "scores.parquet"
    if pq.is_file():
        df = pd.read_parquet(pq)
        return df.to_dict(orient="records")
    jl = run_dir / "scores.jsonl"
    if jl.is_file():
        return [s.model_dump() for s in iter_jsonl(jl, model=Score)]
    return []


def _load_responses(run_dir: Path) -> list[dict[str, Any]]:
    jl = run_dir / "responses.jsonl"
    if jl.is_file():
        return [r.model_dump() for r in iter_jsonl(jl, model=Response)]
    return []


def _load_probe(run_dir: Path) -> list[dict[str, Any]]:
    pq = run_dir / "probe.parquet"
    if pq.is_file():
        return pd.read_parquet(pq).to_dict(orient="records")
    jl = run_dir / "probe.jsonl"
    if jl.is_file():
        rows: list[dict[str, Any]] = []
        for line in jl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return rows
    return []


def build_duckdb(
    build_dir: Path,
    run_dirs: list[Path],
    out: Path = Path("reports/analysis.duckdb"),
) -> Path:
    """Build DuckDB database with tables (items, scores, responses, probe, rejections, gates) and views."""
    ensure_dir(out.parent)
    if out.exists():
        out.unlink()

    item_rows: list[dict[str, Any]] = []
    gate_rows: list[dict[str, Any]] = []
    items_path = build_dir / "items.jsonl"
    if items_path.is_file():
        for it in iter_jsonl(items_path, model=Item):
            knobs = it.difficulty.knobs
            item_rows.append(
                {
                    "item_id": it.item_id,
                    "group_id": it.group_id,
                    "scene_id": it.scene_id,
                    "parent_scene_id": it.parent_scene_id or "",
                    "skill_id": str(it.skill_id),
                    "variant": it.variant.value,
                    "persona": it.persona.value,
                    "band": it.difficulty.band.value,
                    "eligible": it.audited and it.tier < 2,
                    "difficulty_score": float(it.difficulty.score),
                    "answer": json.dumps(it.answer),
                    "o1_answer": json.dumps(it.oracle.o1_answer),
                    "o2_answer": json.dumps(it.oracle.o2_answer),
                    "oracle_agree": bool(it.oracle.agree),
                    "severity_rule": it.severity_rule,
                    "n_rooms": float(knobs.get("n_rooms", 0)),
                    "n_exits": float(knobs.get("n_exits", 0)),
                    "loop_density": float(knobs.get("loop_density", 0.0)),
                    "n_blocked": float(knobs.get("n_blocked", 0)),
                    "n_hazards": float(knobs.get("n_hazards", 0)),
                    "clutter": float(knobs.get("clutter", 0.0)),
                    "label_density": float(knobs.get("label_density", 1.0)),
                    "degradation": float(knobs.get("degradation", 0)),
                    "resolution_long_side": float(knobs.get("resolution_long_side", 1280)),
                }
            )
            for gname, gres in it.gates.items():
                gate_rows.append(
                    {
                        "item_id": it.item_id,
                        "gate": gname,
                        "passed": bool(gres.passed),
                        "reason_code": gres.reason_code or "",
                    }
                )

    rej_rows: list[dict[str, Any]] = []
    rej_path = build_dir / "rejections.jsonl"
    if rej_path.is_file():
        for rj in iter_jsonl(rej_path, model=Rejection):
            rej_rows.append(
                {
                    "record_id": rj.record_id,
                    "gate": rj.gate,
                    "reason_code": rj.reason_code,
                }
            )

    score_rows: list[dict[str, Any]] = []
    resp_rows: list[dict[str, Any]] = []
    probe_rows: list[dict[str, Any]] = []
    for rdir in run_dirs:
        if not rdir.exists():
            continue
        for s in _load_scores(rdir):
            raw_fms = s.get("failure_modes")
            if raw_fms is None:
                fm_json = "[]"
            elif isinstance(raw_fms, str):
                fm_json = raw_fms
            else:
                fm_json = json.dumps([str(x) for x in raw_fms])
            score_rows.append(
                {
                    "run_id": str(s.get("run_id", rdir.name)),
                    "item_id": str(s["item_id"]),
                    "model_id": str(s["model_id"]),
                    "prompt_variant": str(s.get("prompt_variant", "p1")),
                    "correct": bool(s.get("correct", False)),
                    "score_value": float(s.get("score_value", 0.0)),
                    "severity": str(s.get("severity") or ""),
                    "failure_modes_json": fm_json,
                    "abstained": bool(s.get("abstained", False)),
                    "confidence": float(s["confidence"])
                    if s.get("confidence") is not None
                    else None,
                    "skill_id": str(s.get("skill_id", "")),
                    "variant": str(s.get("variant", "orig")),
                    "band": str(s.get("band", "medium")),
                    "persona": str(s.get("persona", "default")),
                    "group_id": str(s.get("group_id", "")),
                }
            )
        for r in _load_responses(rdir):
            resp_rows.append(
                {
                    "run_id": str(r.get("run_id", rdir.name)),
                    "item_id": str(r["item_id"]),
                    "model_id": str(r["model_id"]),
                    "prompt_variant": str(r.get("prompt_variant", "p1")),
                    "parse_ok": bool(r.get("parse_ok", False)),
                    "format_failure": bool(r.get("format_failure", False)),
                    "latency_ms": int(r.get("latency_ms", 0)),
                    "source": str(r.get("source", "live")),
                    "error": str(r.get("error") or ""),
                }
            )
        for p in _load_probe(rdir):
            probe_rows.append(
                {
                    "run_id": str(p.get("run_id", rdir.name)),
                    "item_id": str(p["item_id"]),
                    "model_id": str(p["model_id"]),
                    "edge_f1": float(p.get("edge_f1", 0.0)),
                    "graph_exact": bool(p.get("graph_exact", False)),
                    "wall_f1": float(p.get("wall_f1", 0.0)),
                }
            )

    items_df = pd.DataFrame(
        item_rows,
        columns=[
            "item_id",
            "group_id",
            "scene_id",
            "parent_scene_id",
            "skill_id",
            "variant",
            "persona",
            "band",
            "eligible",
            "difficulty_score",
            "answer",
            "o1_answer",
            "o2_answer",
            "oracle_agree",
            "severity_rule",
            "n_rooms",
            "n_exits",
            "loop_density",
            "n_blocked",
            "n_hazards",
            "clutter",
            "label_density",
            "degradation",
            "resolution_long_side",
        ],
    )
    scores_df = pd.DataFrame(
        score_rows,
        columns=[
            "run_id",
            "item_id",
            "model_id",
            "prompt_variant",
            "correct",
            "score_value",
            "severity",
            "failure_modes_json",
            "abstained",
            "confidence",
            "skill_id",
            "variant",
            "band",
            "persona",
            "group_id",
        ],
    )
    responses_df = pd.DataFrame(
        resp_rows,
        columns=[
            "run_id",
            "item_id",
            "model_id",
            "prompt_variant",
            "parse_ok",
            "format_failure",
            "latency_ms",
            "source",
            "error",
        ],
    )
    probe_df = pd.DataFrame(
        probe_rows,
        columns=["run_id", "item_id", "model_id", "edge_f1", "graph_exact", "wall_f1"],
    )
    rejections_df = pd.DataFrame(rej_rows, columns=["record_id", "gate", "reason_code"])
    gates_df = pd.DataFrame(gate_rows, columns=["item_id", "gate", "passed", "reason_code"])

    con = duckdb.connect(str(out))
    try:
        con.register("_items_df", items_df)
        con.register("_scores_df", scores_df)
        con.register("_responses_df", responses_df)
        con.register("_probe_df", probe_df)
        con.register("_rejections_df", rejections_df)
        con.register("_gates_df", gates_df)

        con.execute("CREATE TABLE items AS SELECT * FROM _items_df")
        con.execute("CREATE TABLE scores AS SELECT * FROM _scores_df")
        con.execute("CREATE TABLE responses AS SELECT * FROM _responses_df")
        con.execute("CREATE TABLE probe AS SELECT * FROM _probe_df")
        con.execute("CREATE TABLE rejections AS SELECT * FROM _rejections_df")
        con.execute("CREATE TABLE gates AS SELECT * FROM _gates_df")

        con.execute(
            """
            CREATE VIEW v_scored AS
                SELECT s.*
                FROM scores s
                WHERE NOT EXISTS (
                    SELECT 1 FROM responses r
                    WHERE r.run_id = s.run_id AND r.item_id = s.item_id
                      AND r.model_id = s.model_id AND r.prompt_variant = s.prompt_variant
                      AND r.error <> ''
                )
            """
        )
        con.execute(
            """
            CREATE VIEW v_primary_scores AS
            WITH eligible AS (
                SELECT s.*
                FROM v_scored s
                JOIN items i ON i.item_id = s.item_id
                WHERE i.eligible = TRUE
                  AND s.prompt_variant = 'p1'
            ), single_run AS (
                SELECT model_id FROM eligible
                GROUP BY model_id
                HAVING COUNT(DISTINCT run_id) = 1 AND COUNT(*) = COUNT(DISTINCT item_id)
            )
            SELECT e.* FROM eligible e JOIN single_run USING (model_id)
            """
        )

        con.execute(
            """
            CREATE VIEW v_group_variants AS
            SELECT
                s.model_id,
                s.group_id,
                ANY_VALUE(s.skill_id) AS skill_id,
                COUNT(DISTINCT s.variant) AS n_variants,
                BOOL_OR(s.variant = 'abl') AS has_abl,
                BOOL_OR(s.variant = 'abl_ctrl') AS has_abl_ctrl,
                BOOL_AND(s.correct) AS all_correct,
                MAX(CASE WHEN s.variant = 'orig' THEN CAST(s.correct AS INT) ELSE NULL END) AS orig_correct,
                CASE
                    WHEN COUNT(DISTINCT CASE WHEN s.variant IN ('orig','flip','dist','abl','abl_ctrl') THEN s.variant END) = 5
                        THEN 'quartet'
                    WHEN COUNT(DISTINCT CASE WHEN s.variant IN ('orig','flip','dist') THEN s.variant END) = 3
                        AND NOT BOOL_OR(s.variant IN ('abl','abl_ctrl'))
                        THEN 'triple'
                    ELSE 'incomplete'
                END AS group_kind
            FROM v_primary_scores s
            GROUP BY s.model_id, s.group_id
            """
        )

        con.execute(
            """
            CREATE VIEW v_quartet AS
            SELECT *
            FROM v_group_variants
            WHERE group_kind IN ('quartet', 'triple')
            """
        )

        con.execute(
            """
            CREATE VIEW v_persona_pairs AS
            SELECT
                a.model_id,
                ia.scene_id,
                a.item_id AS sk02_item_id,
                b.item_id AS sk06_item_id,
                a.correct AS sk02_correct,
                b.correct AS sk06_correct
            FROM v_primary_scores a
            JOIN items ia ON a.item_id = ia.item_id
            JOIN items ib ON ia.scene_id = ib.scene_id
            JOIN v_primary_scores b ON b.item_id = ib.item_id AND b.model_id = a.model_id
                AND b.run_id = a.run_id AND b.prompt_variant = a.prompt_variant
            WHERE a.skill_id = 'sk02_nearest_exit'
              AND b.skill_id = 'sk06_persona_route'
              AND a.variant = 'orig'
              AND b.variant = 'orig'
            """
        )

        con.execute(
            """
            CREATE VIEW v_funnel AS
            SELECT gate, reason_code, COUNT(*) AS n_rejections
            FROM rejections
            GROUP BY gate, reason_code
            ORDER BY n_rejections DESC
            """
        )
    finally:
        con.close()

    return out
