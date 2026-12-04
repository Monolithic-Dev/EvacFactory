"""Tests for Validity Card schema/commands and human audit sample/score."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from evacfactory.analysis.card import build_card
from evacfactory.verify.audit.sample import draw_sample
from evacfactory.verify.audit.score import score_audit


def test_card_json_has_all_keys(tmp_path: Path) -> None:
    art = build_card(
        Path("data/samples"),
        [],
        out_md=tmp_path / "VALIDITY_CARD.md",
        out_json=tmp_path / "validity_card.json",
        reports_dir=tmp_path / "reports",
    )
    required = {
        "yield_funnel",
        "oracle2",
        "baselines",
        "human_audit",
        "variation",
        "quartets",
        "models",
        "findings",
        "commands",
    }
    assert required.issubset(art.data.keys())
    assert (tmp_path / "VALIDITY_CARD.md").is_file()
    assert (tmp_path / "validity_card.json").is_file()
    assert (tmp_path / "reports" / "summary.json").is_file()


def test_every_card_number_has_command(tmp_path: Path) -> None:
    art = build_card(
        Path("data/samples"),
        [],
        out_md=tmp_path / "VALIDITY_CARD.md",
        out_json=tmp_path / "validity_card.json",
        reports_dir=tmp_path / "reports",
    )
    cmds = art.data["commands"]
    for key in ("build", "verify", "analyze", "card"):
        assert key in cmds
        assert isinstance(cmds[key], str) and len(cmds[key]) > 0


def test_audit_sample_and_score(tmp_path: Path) -> None:
    audit_dir = tmp_path / "audit"
    samp = draw_sample(Path("data/samples"), n=12, seed=99, out_dir=audit_dir)
    assert len(samp.item_ids) > 0
    assert (audit_dir / "sheet_auditor1.csv").is_file()
    assert (audit_dir / "gold.csv").is_file()

    # Verify auditor sheet has blank answer column
    with (audit_dir / "sheet_auditor1.csv").open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
        assert all(r["answer"] == "" for r in rows)

    # Create 3 perfect auditor response sheets matching gold
    gold_rows = list(
        csv.DictReader((audit_dir / "gold.csv").open("r", encoding="utf-8", newline=""))
    )
    for idx in (1, 2, 3):
        with (audit_dir / f"responses_auditor{idx}.csv").open(
            "w", encoding="utf-8", newline=""
        ) as fh:
            w = csv.writer(fh)
            w.writerow(["item_id", "answer"])
            for gr in gold_rows:
                w.writerow([gr["item_id"], json.loads(gr["answer"])])

    summary = score_audit(audit_dir, Path("data/samples"))
    assert summary.n == len(gold_rows)
    assert summary.defects == 0
    assert summary.fleiss_kappa == 1.0
    assert (audit_dir / "summary.json").is_file()
