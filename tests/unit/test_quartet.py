"""Tests for GVS quartet/triple separation (T-ANA-02)."""

from __future__ import annotations

import pandas as pd

from evacfactory.analysis.attribution import gvs_and_shortcut_gap


def test_gvs_counts_only_complete_groups() -> None:
    df = pd.DataFrame(
        [
            {
                "model_id": "m1",
                "group_id": "g_complete",
                "group_kind": "quartet",
                "all_correct": True,
                "orig_correct": 1,
            },
            {
                "model_id": "m1",
                "group_id": "g_incomplete",
                "group_kind": "incomplete",
                "all_correct": False,
                "orig_correct": 1,
            },
        ]
    )
    res = gvs_and_shortcut_gap(df)
    assert res["m1"]["n_groups"] == 1
    assert res["m1"]["gvs"] == 1.0


def test_triples_reported_separately() -> None:
    df = pd.DataFrame(
        [
            {
                "model_id": "m1",
                "group_id": "q1",
                "group_kind": "quartet",
                "all_correct": True,
                "orig_correct": 1,
            },
            {
                "model_id": "m1",
                "group_id": "q2",
                "group_kind": "quartet",
                "all_correct": False,
                "orig_correct": 1,
            },
            {
                "model_id": "m1",
                "group_id": "t1",
                "group_kind": "triple",
                "all_correct": True,
                "orig_correct": 1,
            },
        ]
    )
    res = gvs_and_shortcut_gap(df)
    assert res["m1"]["n_quartets"] == 2
    assert res["m1"]["n_triples"] == 1
    assert res["m1"]["gvs_quartet"] == 0.5
    assert res["m1"]["gvs_triple"] == 1.0
