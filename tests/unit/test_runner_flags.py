import asyncio
from pathlib import Path
from typing import Any

from evacfactory.core.config import ModelEntry, ModelsConfig
from evacfactory.harness.adapters.base import AdapterResult, ModelAdapter
from evacfactory.harness.runner import run_eval
from evacfactory.pipeline import build_dataset


class _SpyAdapter(ModelAdapter):
    provider = "spy"

    def __init__(self, model_id: str = "spy") -> None:
        self.model_id = model_id
        self.seen: list[dict[str, Any]] = []

    async def answer(
        self,
        *,
        system: str,
        user_text: str,
        image_png: bytes,
        max_tokens: int,
        temperature: float = 0.0,
        json_schema: dict[str, Any] | None = None,
    ) -> AdapterResult:
        _ = (system, max_tokens, temperature, json_schema)
        self.seen.append(
            {"user_text": user_text, "image_len": len(image_png), "image_bytes": image_png}
        )
        return AdapterResult(raw_text='{"answer":"Yes","confidence":0.9}', latency_ms=1)


def test_blind_baseline_sends_no_image(tmp_path: Path) -> None:
    bdir = tmp_path / "build"
    build_dataset(1, 4, 0, bdir)
    spy = _SpyAdapter()
    mc = ModelsConfig(models=[ModelEntry(id="spy", provider="spy", api_model="spy")])
    asyncio.run(
        run_eval(
            bdir,
            ["spy"],
            sample=3,
            run_id="r_blind",
            baseline="blind",
            models_config=mc,
            cache_path=tmp_path / "c.sqlite",
            runs_root=tmp_path / "runs",
            adapters={"spy": spy},
        )
    )
    assert len(spy.seen) > 0
    assert all(s["image_len"] == 0 for s in spy.seen)


def test_cache_ns_and_repeat_runs(tmp_path: Path) -> None:
    bdir = tmp_path / "build"
    build_dataset(1, 4, 0, bdir)
    spy = _SpyAdapter()
    mc = ModelsConfig(models=[ModelEntry(id="spy", provider="spy", api_model="spy")])
    summary = asyncio.run(
        run_eval(
            bdir,
            ["spy"],
            sample=3,
            run_id="r_rep",
            repeat=2,
            cache_ns="ns",
            models_config=mc,
            cache_path=tmp_path / "c.sqlite",
            runs_root=tmp_path / "runs",
            adapters={"spy": spy},
        )
    )
    assert summary.calls == 6
    assert summary.cache_hits == 0
