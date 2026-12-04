import asyncio
import json
from pathlib import Path

import pandas as pd

from evacfactory.core.config import ModelEntry, ModelsConfig
from evacfactory.core.io import read_jsonl
from evacfactory.core.schemas import Item, Response
from evacfactory.harness.probes import run_probe
from evacfactory.harness.replay import ReplayStore
from evacfactory.harness.runner import ask_one, run_eval
from evacfactory.pipeline import build_dataset


def test_eval_with_mock_and_replay_and_probe(tmp_path: Path) -> None:
    bdir = tmp_path / "build"
    build_dataset(base_seed=1, n=12, tier=0, out_dir=bdir)
    items = read_jsonl(bdir / "items.jsonl", model=Item)
    assert len(items) >= 10

    mc = ModelsConfig(
        models=[
            ModelEntry(
                id="mock_perf", provider="mock", api_model="perfect", concurrency=4, rpm=600
            ),
            ModelEntry(
                id="mock_abst", provider="mock", api_model="abstainer", concurrency=4, rpm=600
            ),
        ]
    )
    runs_root = tmp_path / "runs"
    cache_p = tmp_path / "cache.sqlite"

    # 1. Dry run makes 0 calls
    dry = asyncio.run(
        run_eval(
            bdir,
            ["mock_perf"],
            sample=10,
            run_id="r_dry",
            dry_run=True,
            models_config=mc,
            cache_path=cache_p,
            runs_root=runs_root,
        )
    )
    assert dry.dry_run is True
    assert dry.calls == 0

    # 2. Live mock run
    summary = asyncio.run(
        run_eval(
            bdir,
            ["mock_perf", "mock_abst"],
            sample=10,
            run_id="r001",
            models_config=mc,
            cache_path=cache_p,
            runs_root=runs_root,
        )
    )
    assert summary.calls == 20
    df = pd.read_parquet(runs_root / "r001" / "scores.parquet")
    assert len(df) == 20
    perf_acc = df[df["model_id"] == "mock_perf"]["correct"].mean()
    abst_df = df[(df["model_id"] == "mock_abst") & (df["skill_id"] != "sk04_cutoff_set")]
    abst_rate = abst_df["abstained"].mean()
    assert perf_acc == 1.0
    assert abst_rate == 1.0

    # 3. Resume does not duplicate lines
    res2 = asyncio.run(
        run_eval(
            bdir,
            ["mock_perf", "mock_abst"],
            sample=10,
            run_id="r001",
            resume=True,
            models_config=mc,
            cache_path=cache_p,
            runs_root=runs_root,
        )
    )
    assert res2.calls == 0
    resps = read_jsonl(runs_root / "r001" / "responses.jsonl", model=Response)
    assert len(resps) == 20
    persisted = json.loads((runs_root / "r001" / "summary.json").read_text(encoding="utf-8"))
    assert persisted["calls"] == 20

    # 4. ReplayStore serves ask_one in replay mode
    store = ReplayStore(runs_root)
    sampled_item = next(it for it in items if it.item_id == resps[0].item_id)
    rep = asyncio.run(ask_one(sampled_item, mc.models[0], "p1", mode="replay", replay_store=store))
    assert rep.source == "replay"

    # 5. Probe runs cleanly
    probe_res = asyncio.run(
        run_probe(
            bdir, ["mock_perf"], sample=5, run_id="r001p", models_config=mc, runs_root=runs_root
        )
    )
    assert len(probe_res) == 5
    assert all(0.0 <= p.edge_f1 <= 1.0 for p in probe_res)
