"""E2E analysis test with mock perfect/euclid/random models (T-ANA-03)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from evacfactory.analysis import run_all
from evacfactory.analysis.card import build_card
from evacfactory.core.io import iter_jsonl
from evacfactory.core.schemas import Item, Response, Score, Severity


def test_mock_models_reproduce_expected_metrics(tmp_path: Path) -> None:
    build_dir = Path("data/samples")
    items = list(iter_jsonl(build_dir / "items.jsonl", model=Item))
    assert len(items) >= 10

    run_dir = tmp_path / "runs" / "r001"
    run_dir.mkdir(parents=True, exist_ok=True)

    scores: list[dict] = []
    resps: list[dict] = []
    for idx, it in enumerate(items):
        # perfect: always right; random: ~50% right; euclid: 25% right
        for mid, is_ok in (
            ("perfect", True),
            ("random", idx % 2 == 0),
            ("euclid", idx % 4 == 0),
        ):
            sc = Score(
                run_id="r001",
                item_id=it.item_id,
                model_id=mid,
                prompt_variant="p1",
                correct=is_ok,
                score_value=1.0 if is_ok else 0.0,
                severity=None if is_ok else Severity.CRITICAL,
                failure_modes=[] if is_ok else ["FM_EUCLID"],
                abstained=False,
                confidence=0.9,
                skill_id=it.skill_id,
                variant=it.variant,
                band=it.difficulty.band,
                persona=it.persona,
                group_id=it.group_id,
            )
            scores.append(sc.model_dump())
            resp = Response(
                run_id="r001",
                item_id=it.item_id,
                model_id=mid,
                provider="mock",
                prompt_variant="p1",
                raw_text=json.dumps({"answer": it.answer if is_ok else "wrong"}),
                parsed={"answer": it.answer if is_ok else "wrong"},
                parse_ok=True,
                format_failure=False,
                latency_ms=10,
                cache_key=f"{mid}-{it.item_id}",
                source="live",
                ts="2026-12-04T00:00:00Z",
            )
            resps.append(resp.model_dump())

    pd.DataFrame(scores).to_parquet(run_dir / "scores.parquet", index=False)
    (run_dir / "responses.jsonl").write_text(
        "\n".join(json.dumps(r) for r in resps) + "\n", encoding="utf-8"
    )

    reports_dir = tmp_path / "reports"
    res = run_all([run_dir], out=reports_dir, build_dir=build_dir)
    assert res["db_path"].is_file()
    assert len(res["tables"]) == 6
    assert len(res["figures"]) == 10

    t1 = pd.read_csv(reports_dir / "tables" / "T1_overall.csv").set_index("model_id")
    assert t1.loc["perfect", "acc"] == 1.0
    assert 0.3 <= t1.loc["random", "acc"] <= 0.7
    assert t1.loc["euclid", "acc"] < t1.loc["perfect", "acc"]

    card_art = build_card(
        build_dir,
        [run_dir],
        out_md=tmp_path / "VALIDITY_CARD.md",
        out_json=tmp_path / "validity_card.json",
        reports_dir=reports_dir,
    )
    assert len(card_art.data["models"]) == 3
    assert (reports_dir / "summary_r001.json").is_file()
