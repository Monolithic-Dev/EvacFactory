import asyncio
from pathlib import Path

import pytest

from evacfactory.core.config import ModelEntry, ModelsConfig
from evacfactory.harness.adapters.mock import MockAdapter
from evacfactory.harness.budget import BudgetExceeded, BudgetGuard
from evacfactory.harness.runner import run_eval
from evacfactory.pipeline import build_dataset


def test_estimate_without_prices() -> None:
    mcfg = ModelEntry(
        id="m1", provider="openai", api_model="gpt", usd_per_mtok_in=None, usd_per_mtok_out=None
    )
    est = BudgetGuard.estimate(100, mcfg)
    assert est.calls == 100
    assert est.usd is None
    assert est.tokens > 0


def test_budget_exceeded_stops_and_resumes(tmp_path: Path) -> None:
    build_dir = tmp_path / "build"
    build_dataset(base_seed=1, n=6, tier=0, out_dir=build_dir)

    mcfg = ModelEntry(
        id="m1",
        provider="mock",
        api_model="perfect",
        usd_per_mtok_in=100.0,
        usd_per_mtok_out=100.0,
        concurrency=1,
    )
    mc = ModelsConfig(models=[mcfg])

    with pytest.raises(BudgetExceeded):
        asyncio.run(
            run_eval(
                build_dir,
                ["m1"],
                sample=10,
                run_id="r_budget",
                max_usd=0.05,
                models_config=mc,
                cache_path=tmp_path / "cache.sqlite",
                runs_root=tmp_path / "runs",
                adapters={"m1": MockAdapter("m1", "perfect")},
            )
        )

    # Resume with higher cap completes without error
    summary = asyncio.run(
        run_eval(
            build_dir,
            ["m1"],
            sample=10,
            run_id="r_budget",
            max_usd=10.0,
            resume=True,
            models_config=mc,
            cache_path=tmp_path / "cache.sqlite",
            runs_root=tmp_path / "runs",
            adapters={"m1": MockAdapter("m1", "perfect")},
        )
    )
    assert summary.calls > 0
