import asyncio
from pathlib import Path

from evacfactory.core.config import ModelEntry
from evacfactory.core.constants import ANS_CBD, ANS_NO_EXIT
from evacfactory.core.schemas import AnswerType, Band, Difficulty, Evidence, OracleResult, SkillId
from evacfactory.core.schemas import Item
from evacfactory.harness.adapters.mock import MockAdapter
from evacfactory.harness.cache import LLMCache, cache_key
from evacfactory.harness.runner import ask_one


def _dummy_item() -> Item:
    return Item(
        item_id="evac-s0001-n0001-q01-orig",
        group_id="evac-s0001-n0001-q01",
        scene_id="evac-s0001-n0001",
        build_id="b0001-t0",
        base_seed=1,
        index=1,
        skill_id=SkillId.SK02_NEAREST_EXIT,
        question_text="Which exit?",
        answer_type=AnswerType.CHOICE,
        options=["Exit A", "Exit B", ANS_NO_EXIT, ANS_CBD],
        answer="Exit A",
        image_path="",
        image_sha256="deadbeef",
        idbuf_path="",
        overlay_path="",
        difficulty=Difficulty(score=0.2, band=Band.EASY, knobs={}),
        evidence=Evidence(elements=["D01"]),
        oracle=OracleResult(o1_answer="Exit A"),
        severity_rule="exit_choice",
    )


def test_second_run_zero_calls(tmp_path: Path) -> None:
    it = _dummy_item()
    adp = MockAdapter("m1", "perfect", {it.item_id: it})
    cache = LLMCache(tmp_path / "cache.sqlite")
    mcfg = ModelEntry(id="m1", provider="mock", api_model="perfect")

    r1 = asyncio.run(ask_one(it, mcfg, "p1", mode="live", cache=cache, adapter=adp))
    r2 = asyncio.run(ask_one(it, mcfg, "p1", mode="live", cache=cache, adapter=adp))
    assert r1.source == "live"
    assert r2.source == "cache"
    assert adp.calls == 1
    cache.close()


def test_prompt_byte_change_misses() -> None:
    k1 = cache_key("m1", "p1", "sys1", "usr1", "img1", {})
    k2 = cache_key("m1", "p1", "sys1", "usr2", "img1", {})
    assert k1 != k2


def test_concurrent_same_key_single_call(tmp_path: Path) -> None:
    it = _dummy_item()
    adp = MockAdapter("m1", "perfect", {it.item_id: it})
    cache = LLMCache(tmp_path / "cache.sqlite")
    mcfg = ModelEntry(id="m1", provider="mock", api_model="perfect")

    async def _run() -> list:
        return await asyncio.gather(
            ask_one(it, mcfg, "p1", mode="live", cache=cache, adapter=adp),
            ask_one(it, mcfg, "p1", mode="live", cache=cache, adapter=adp),
        )

    res = asyncio.run(_run())
    assert adp.calls == 1
    assert any(r.source == "cache" for r in res)
    cache.close()
