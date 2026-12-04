"""Human audit scorer (`evacfactory audit-score`)."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from evacfactory.analysis.stats import clopper_pearson_upper, fleiss_kappa
from evacfactory.core.version import git_short_hash


@dataclass
class AuditSummary:
    n: int
    defects: int
    upper_bound_95: float
    fleiss_kappa: float
    auditor_acc: dict[str, float]
    summary_path: Path


def _norm(val: Any) -> str:
    return " ".join(str(val).strip().casefold().split())


def score_audit(audit_dir: Path, build_dir: Path | None = None) -> AuditSummary:
    """Score auditor responses against gold.csv & adjudication.csv, writing audit/summary.json."""
    _ = build_dir
    gold_path = audit_dir / "gold.csv"
    gold_map: dict[str, str] = {}
    if gold_path.is_file():
        with gold_path.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                raw = row.get("answer", "")
                try:
                    parsed = json.loads(raw)
                except Exception:
                    parsed = raw
                gold_map[row["item_id"]] = _norm(parsed)

    n = len(gold_map)
    auditor_files = sorted(audit_dir.glob("responses_*.csv"))
    auditor_acc: dict[str, float] = {}
    per_item_correct: dict[str, list[int]] = {iid: [] for iid in gold_map}

    for af in auditor_files:
        hits = 0
        seen = 0
        with af.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                iid = row.get("item_id", "")
                if iid not in gold_map:
                    continue
                seen += 1
                ok = int(_norm(row.get("answer", "")) == gold_map[iid])
                hits += ok
                per_item_correct[iid].append(ok)
        auditor_acc[af.stem] = round(hits / seen if seen else 0.0, 4)

    # Fleiss' kappa across 2 categories (incorrect=0, correct=1)
    kappa_rows: list[list[int]] = []
    for _iid, vals in per_item_correct.items():
        if len(vals) >= 2:
            c1 = sum(vals)
            c0 = len(vals) - c1
            kappa_rows.append([c0, c1])
    kappa = fleiss_kappa(kappa_rows) if kappa_rows else 0.0

    # Defects from adjudication.csv (status != 'ok')
    defects = 0
    adj_path = audit_dir / "adjudication.csv"
    if adj_path.is_file():
        with adj_path.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                verdict = (row.get("verdict") or "ok").strip().lower()
                if verdict in {"gold_wrong", "ambiguous", "evidence_not_visible"}:
                    defects += 1

    ub95 = clopper_pearson_upper(defects, n, alpha=0.05)

    info_path = audit_dir / "manifest_info.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.is_file() else {}
    frozen_commit = info.get("frozen_commit") or git_short_hash()

    payload = {
        "n": n,
        "defects": defects,
        "upper_bound_95": round(ub95, 6),
        "fleiss_kappa": round(kappa, 4),
        "auditor_acc": auditor_acc,
        "frozen_commit": frozen_commit,
        "item_ids": list(gold_map.keys()),
    }
    summary_path = audit_dir / "summary.json"
    summary_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return AuditSummary(
        n=n,
        defects=defects,
        upper_bound_95=ub95,
        fleiss_kappa=kappa,
        auditor_acc=auditor_acc,
        summary_path=summary_path,
    )
