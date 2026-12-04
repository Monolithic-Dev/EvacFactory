"""Async evaluation runner with stratified sampling, cache, retry, budget guard, and resume."""

from __future__ import annotations

import asyncio
import json
import os
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import numpy as np
from aiolimiter import AsyncLimiter
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from evacfactory.core.config import ModelEntry, ModelsConfig, load_models_config
from evacfactory.core.hashing import canonical_json, sha256_bytes, sha256_file
from evacfactory.core.io import ensure_dir, iter_jsonl, read_jsonl
from evacfactory.core.schemas import Family, Item, Response, SceneSpec, Score
from evacfactory.core.version import git_short_hash
from evacfactory.families.gauge.schemas import GaugeScene
from evacfactory.harness.adapters.anthropic import AdapterError
from evacfactory.harness.adapters.base import AdapterResult, ModelAdapter
from evacfactory.harness.adapters.registry import build_adapter
from evacfactory.harness.budget import BudgetExceeded, BudgetGuard, call_cost_usd
from evacfactory.harness.cache import LLMCache, cache_key
from evacfactory.harness.parse import parse_answer
from evacfactory.harness.prompts import Prompts, build_prompt, load_prompts
from evacfactory.harness.replay import ReplayStore
from evacfactory.harness.scoring import score_response, write_scores


@dataclass
class RunSummary:
    run_id: str
    calls: int = 0
    cache_hits: int = 0
    format_failures: int = 0
    errors: int = 0
    total_tokens: int = 0
    spent_usd: float = 0.0
    dry_run: bool = False
    estimates: dict[str, dict[str, Any]] = field(default_factory=dict)


def _stratified_order(items: list[Item], rng: np.random.Generator) -> list[Item]:
    buckets: dict[tuple[str, str], list[Item]] = defaultdict(list)
    for it in items:
        buckets[(it.skill_id.value, it.difficulty.band.value)].append(it)

    keys = sorted(buckets)
    for k in keys:
        perm = rng.permutation(len(buckets[k]))
        buckets[k] = [buckets[k][int(i)] for i in perm]

    chosen: list[Item] = []
    ptrs = {k: 0 for k in keys}
    while len(chosen) < len(items):
        progressed = False
        for k in keys:
            if ptrs[k] < len(buckets[k]):
                chosen.append(buckets[k][ptrs[k]])
                ptrs[k] += 1
                progressed = True
        if not progressed:
            break
    return chosen


def _sample_groups(items: list[Item], sample: int, rng: np.random.Generator) -> list[Item]:
    groups: dict[str, list[Item]] = defaultdict(list)
    for item in items:
        groups[item.group_id].append(item)
    representatives = [
        next((i for i in group if i.variant.value == "orig"), group[0]) for group in groups.values()
    ]
    ordered = _stratified_order(representatives, rng)
    chosen: list[Item] = []
    for item in ordered:
        group = groups[item.group_id]
        if sample <= 0 or len(chosen) + len(group) <= sample:
            chosen.extend(group)
    if items and not chosen:
        raise ValueError("Sample limit is smaller than every question group")
    return chosen


def _now_iso() -> str:
    return datetime.now(tz=UTC).isoformat()


async def _call_with_retry(
    adapter: ModelAdapter,
    *,
    system: str,
    user_text: str,
    image_png: bytes,
    max_tokens: int,
    temperature: float,
) -> tuple[AdapterResult, int]:
    attempts = 0

    @retry(
        reraise=True,
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=1, max=16),
        retry=retry_if_exception(lambda e: isinstance(e, AdapterError) and e.retriable),
    )
    async def _do() -> AdapterResult:
        nonlocal attempts
        attempts += 1
        return await adapter.answer(
            system=system,
            user_text=user_text,
            image_png=image_png,
            max_tokens=max_tokens,
            temperature=temperature,
        )

    res = await _do()
    return res, max(0, attempts - 1)


async def ask_one(
    item: Item,
    model_cfg: ModelEntry,
    prompt_variant: Literal["p1", "p2", "p3"],
    *,
    mode: Literal["auto", "live", "replay"] = "auto",
    run_id: str = "live",
    build_dir: Path | None = None,
    replay_store: ReplayStore | None = None,
    cache: LLMCache | None = None,
    adapter: ModelAdapter | None = None,
    budget: BudgetGuard | None = None,
    prompts: Prompts | None = None,
    baseline: Literal["blind", "swap"] | None = None,
    override_image_path: Path | None = None,
    cache_ns: str = "",
) -> Response:
    """Ask a single model on one item, supporting replay, cache, and live modes."""
    if mode == "replay" and replay_store is not None:
        rep = replay_store.get(item.item_id, model_cfg.id, prompt_variant)
        if rep is not None:
            return rep.model_copy(update={"source": "replay"})

    if mode == "auto" and replay_store is not None:
        rep = replay_store.get(item.item_id, model_cfg.id, prompt_variant)
        if rep is not None:
            return rep.model_copy(update={"source": "replay"})

    built = build_prompt(item, prompt_variant, prompts=prompts, blind=(baseline == "blind"))
    if baseline == "blind":
        img_bytes = b""
        img_sha = "blind"
    else:
        img_p = override_image_path or (
            build_dir / item.image_path if build_dir else Path(item.image_path)
        )
        img_bytes = (
            img_p.read_bytes()
            if (override_image_path or item.image_path) and img_p.is_file()
            else b""
        )
        img_sha = sha256_bytes(img_bytes) if override_image_path else item.image_sha256

    ckey = cache_key(
        model_cfg.id,
        prompt_variant,
        built.system_sha,
        built.user_sha,
        img_sha,
        {"max_tokens": model_cfg.max_tokens, "temperature": model_cfg.temperature},
        namespace=cache_ns,
    )

    if cache is not None:
        async with cache.lock_for(ckey):
            hit = cache.get(ckey)
            if hit is not None:
                parsed = parse_answer(hit.raw_text, item.answer_type, item.options)
                return Response(
                    run_id=run_id,
                    item_id=item.item_id,
                    model_id=model_cfg.id,
                    provider=model_cfg.provider,
                    prompt_variant=prompt_variant,
                    cache_key=ckey,
                    raw_text=hit.raw_text[:20480],
                    parsed=parsed.parsed,
                    parse_ok=parsed.ok,
                    format_failure=not parsed.ok,
                    latency_ms=hit.latency_ms,
                    input_tokens=hit.input_tokens,
                    output_tokens=hit.output_tokens,
                    cost_usd=call_cost_usd(hit.input_tokens, hit.output_tokens, model_cfg),
                    retries=0,
                    error=None,
                    ts=_now_iso(),
                    source="cache",
                )

            if mode == "replay":
                raise RuntimeError(f"Replay miss for {item.item_id} / {model_cfg.id}")

            if budget is not None:
                budget.check()

            adp = adapter or build_adapter(model_cfg)
            user_text = (
                f"{built.user_text}\n[[item:{item.item_id}]]"
                if adp.provider == "mock"
                else built.user_text
            )
            return await _execute_live_and_cache(
                adp=adp,
                item=item,
                model_cfg=model_cfg,
                prompt_variant=prompt_variant,
                run_id=run_id,
                ckey=ckey,
                system=built.system,
                user_text=user_text,
                img_bytes=img_bytes,
                cache=cache,
                budget=budget,
            )

    if mode == "replay":
        raise RuntimeError(f"Replay miss for {item.item_id} / {model_cfg.id}")

    if budget is not None:
        budget.check()

    adp = adapter or build_adapter(model_cfg)
    user_text = (
        f"{built.user_text}\n[[item:{item.item_id}]]" if adp.provider == "mock" else built.user_text
    )
    return await _execute_live_and_cache(
        adp=adp,
        item=item,
        model_cfg=model_cfg,
        prompt_variant=prompt_variant,
        run_id=run_id,
        ckey=ckey,
        system=built.system,
        user_text=user_text,
        img_bytes=img_bytes,
        cache=None,
        budget=budget,
    )


async def _execute_live_and_cache(
    *,
    adp: ModelAdapter,
    item: Item,
    model_cfg: ModelEntry,
    prompt_variant: Literal["p1", "p2", "p3"],
    run_id: str,
    ckey: str,
    system: str,
    user_text: str,
    img_bytes: bytes,
    cache: LLMCache | None,
    budget: BudgetGuard | None,
) -> Response:
    try:
        res, retries = await _call_with_retry(
            adp,
            system=system,
            user_text=user_text,
            image_png=img_bytes,
            max_tokens=model_cfg.max_tokens,
            temperature=model_cfg.temperature,
        )
    except AdapterError as exc:
        return Response(
            run_id=run_id,
            item_id=item.item_id,
            model_id=model_cfg.id,
            provider=model_cfg.provider,
            prompt_variant=prompt_variant,
            cache_key=ckey,
            raw_text="",
            parsed=None,
            parse_ok=False,
            format_failure=False,
            latency_ms=0,
            retries=0,
            error=str(exc),
            ts=_now_iso(),
            source="live",
        )

    if budget is not None:
        budget.record(res.input_tokens, res.output_tokens, model_cfg)

    parsed = parse_answer(res.raw_text, item.answer_type, item.options)
    if not parsed.ok:
        # One structured retry with explicit JSON reminder
        try:
            res2, r2 = await _call_with_retry(
                adp,
                system=system,
                user_text=user_text + "\n\nReturn only valid JSON.",
                image_png=img_bytes,
                max_tokens=model_cfg.max_tokens,
                temperature=model_cfg.temperature,
            )
            retries += 1 + r2
            if budget is not None:
                budget.record(res2.input_tokens, res2.output_tokens, model_cfg)
            res = res2
            parsed = parse_answer(res.raw_text, item.answer_type, item.options)
        except AdapterError:
            pass

    if cache is not None and not res.error:
        cache.put(
            ckey,
            res.raw_text[:20480],
            res.input_tokens,
            res.output_tokens,
            res.latency_ms,
            res.finish_reason,
        )

    cost = call_cost_usd(res.input_tokens, res.output_tokens, model_cfg)
    return Response(
        run_id=run_id,
        item_id=item.item_id,
        model_id=model_cfg.id,
        provider=model_cfg.provider,
        prompt_variant=prompt_variant,
        cache_key=ckey,
        raw_text=res.raw_text[:20480],
        parsed=parsed.parsed,
        parse_ok=parsed.ok,
        format_failure=not parsed.ok,
        latency_ms=res.latency_ms,
        input_tokens=res.input_tokens,
        output_tokens=res.output_tokens,
        cost_usd=cost,
        retries=retries,
        error=res.error,
        ts=_now_iso(),
        source="live",
    )


async def run_eval(
    build_dir: Path,
    model_ids: list[str],
    *,
    sample: int = 1500,
    prompt: Literal["p1", "p2", "p3"] = "p1",
    run_id: str = "r001",
    max_usd: float | None = None,
    resume: bool = True,
    dry_run: bool = False,
    seed: int | None = None,
    baseline: Literal["blind", "swap"] | None = None,
    cache_ns: str = "",
    repeat: int = 1,
    models_config: ModelsConfig | None = None,
    models_config_path: Path = Path("configs/models.yaml"),
    cache_path: Path = Path("data/cache/llm_cache.sqlite"),
    runs_root: Path = Path("data/runs"),
    adapters: dict[str, ModelAdapter] | None = None,
) -> RunSummary:
    """Run evaluation over `build_dir/items.jsonl` for `model_ids`."""
    mcfg_all = models_config or load_models_config(models_config_path)
    cfg_by_id = {m.id: m for m in mcfg_all.models}
    selected_cfgs: list[ModelEntry] = []
    for mid in model_ids:
        if mid in cfg_by_id:
            selected_cfgs.append(cfg_by_id[mid])
        elif adapters and mid in adapters:
            selected_cfgs.append(ModelEntry(id=mid, provider=adapters[mid].provider, api_model=mid))
        else:
            raise KeyError(f"Model {mid!r} not found in {models_config_path}")

    items: list[Item] = read_jsonl(build_dir / "items.jsonl", model=Item)
    scenes_path = build_dir / "scenes.jsonl"
    scene_model = GaugeScene if items and items[0].family == Family.GAUGE else SceneSpec
    scenes_list = read_jsonl(scenes_path, model=scene_model) if scenes_path.is_file() else []
    scenes_by_id = {s.scene_id: s for s in scenes_list}

    run_seed = seed if seed is not None else int(sha256_bytes(run_id.encode())[:8], 16)
    rng = np.random.default_rng(run_seed)
    sampled = _sample_groups(items, sample, rng)

    summary = RunSummary(run_id=run_id, dry_run=dry_run)
    for mcfg in selected_cfgs:
        est = BudgetGuard.estimate(len(sampled) * repeat, mcfg)
        summary.estimates[mcfg.id] = {"calls": est.calls, "usd": est.usd, "tokens": est.tokens}

    if dry_run:
        return summary

    # Prepare swap image map if baseline == "swap"
    swap_map: dict[str, Path] = {}
    if baseline == "swap" and len(sampled) >= 2:
        unique_imgs = sorted({it.image_path for it in sampled if it.image_path})
        for it in sampled:
            others = [p for p in unique_imgs if p != it.image_path]
            pick = others[int(rng.integers(0, len(others)))] if others else it.image_path
            swap_map[it.item_id] = build_dir / pick

    run_dir = ensure_dir(runs_root / run_id)
    resp_path = run_dir / "responses.jsonl"
    prompts = load_prompts()

    run_cfg = {
        "run_id": run_id,
        "models": [m.id for m in selected_cfgs],
        "prompt": prompt,
        "prompts_sha": {
            "system": sha256_bytes(prompts.system.encode("utf-8")),
            prompt: sha256_bytes(prompts.variant_text(prompt).encode("utf-8")),
        },
        "sample": len(sampled),
        "item_ids": [item.item_id for item in sampled],
        "seed": run_seed,
        "commit": git_short_hash(),
        "build_dir": str(build_dir),
        "items_sha256": sha256_file(build_dir / "items.jsonl"),
        "model_configs": [m.model_dump(mode="json") for m in selected_cfgs],
        "max_usd": max_usd,
        "baseline": baseline,
        "cache_namespace": cache_ns,
        "repeat": repeat,
    }
    cfg_path = run_dir / "run_config.json"
    done_keys: set[tuple[str, str, str]] = set()
    existing_responses: list[Response] = []
    if resume and resp_path.is_file():
        previous = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
        resume_keys = run_cfg.keys() - {"commit", "max_usd", "build_dir"}
        if any(previous.get(key) != run_cfg[key] for key in resume_keys):
            raise ValueError("Run configuration differs from the saved run. Use a new run ID.")
        if repeat > 1:
            raise ValueError("Use a new run ID for repeat evaluations.")
        for response in iter_jsonl(resp_path, model=Response):
            existing_responses.append(response)
            done_keys.add((response.item_id, response.model_id, response.prompt_variant))

    cfg_path.write_text(json.dumps(run_cfg, indent=2, sort_keys=True), encoding="utf-8")
    cache = LLMCache(cache_path)
    budget = BudgetGuard(max_usd=max_usd)
    budget.spent_usd = sum(
        response.cost_usd or 0.0 for response in existing_responses if response.source == "live"
    )
    item_lookup = {item.item_id: item for item in sampled}

    new_responses: list[Response] = []
    write_lock = asyncio.Lock()

    try:
        with resp_path.open("ab" if resume else "wb") as fh:
            for mcfg in selected_cfgs:
                adp = (adapters or {}).get(mcfg.id) or build_adapter(mcfg, item_lookup=item_lookup)
                sem = asyncio.Semaphore(max(1, mcfg.concurrency))
                limiter = AsyncLimiter(max(1, mcfg.rpm), 60.0)

                async def _run_task(
                    it: Item,
                    rep_idx: int,
                    mcfg_ref: ModelEntry = mcfg,
                    adp_ref: ModelAdapter = adp,
                    sem_ref: asyncio.Semaphore = sem,
                    lim_ref: AsyncLimiter = limiter,
                ) -> None:
                    ns = f"{cache_ns}#{rep_idx}" if repeat > 1 else cache_ns
                    if repeat == 1 and (it.item_id, mcfg_ref.id, prompt) in done_keys:
                        return
                    async with sem_ref, lim_ref:
                        resp = await ask_one(
                            it,
                            mcfg_ref,
                            prompt,
                            mode="live",
                            run_id=run_id,
                            build_dir=build_dir,
                            cache=cache,
                            adapter=adp_ref,
                            budget=budget,
                            prompts=prompts,
                            baseline=baseline,
                            override_image_path=swap_map.get(it.item_id),
                            cache_ns=ns,
                        )
                    async with write_lock:
                        fh.write(canonical_json(resp))
                        fh.write(b"\n")
                        new_responses.append(resp)
                        if len(new_responses) % 50 == 0:
                            fh.flush()
                            os.fsync(fh.fileno())
                        summary.calls += 1
                        if resp.source == "cache":
                            summary.cache_hits += 1
                        if resp.format_failure:
                            summary.format_failures += 1
                        if resp.error:
                            summary.errors += 1
                        summary.total_tokens += (resp.input_tokens or 0) + (resp.output_tokens or 0)

                tasks = [_run_task(it, rep) for rep in range(1, repeat + 1) for it in sampled]
                await asyncio.gather(*tasks)
            fh.flush()
    except BudgetExceeded:
        summary.spent_usd = round(budget.spent_usd, 6)
        raise
    finally:
        cache.close()

    summary.spent_usd = round(budget.spent_usd, 6)
    all_responses = existing_responses + new_responses
    scores: list[Score] = []
    for resp in all_responses:
        it = item_lookup.get(resp.item_id)
        if it is None or resp.error:
            continue
        scores.append(score_response(it, scenes_by_id.get(it.scene_id), resp))
    write_scores(scores, run_dir / "scores.parquet")

    (run_dir / "summary.json").write_text(
        json.dumps(
            {
                "run_id": summary.run_id,
                "calls": len(all_responses),
                "cache_hits": sum(response.source == "cache" for response in all_responses),
                "format_failures": sum(response.format_failure for response in all_responses),
                "errors": sum(bool(response.error) for response in all_responses),
                "total_tokens": sum(
                    (response.input_tokens or 0) + (response.output_tokens or 0)
                    for response in all_responses
                ),
                "spent_usd": summary.spent_usd,
            },
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return summary
