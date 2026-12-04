"""Item lookup, overlay, proof, ask, and manual score routes."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse

from evacfactory.api.deps import (
    BuildStore,
    RateLimiter,
    get_app_mode,
    get_rate_limiter,
    get_replay,
    get_settings,
    get_store,
    require_token,
    validate_id,
)
from evacfactory.api.errors import (
    budget_exceeded,
    mode_not_supported,
    model_unavailable,
    not_found,
)
from evacfactory.api.models import (
    AskRequest,
    AskResult,
    ProofResponse,
    PublicItem,
    ScoreRequest,
    ScoreResult,
)
from evacfactory.core.config import ModelEntry, load_models_config
from evacfactory.core.schemas import Response
from evacfactory.harness.adapters.registry import MissingCredentials
from evacfactory.harness.budget import BudgetExceeded, BudgetGuard
from evacfactory.harness.cache import LLMCache
from evacfactory.harness.replay import ReplayStore
from evacfactory.harness.runner import ask_one
from evacfactory.harness.scoring import score_response

router = APIRouter(tags=["items"], dependencies=[Depends(require_token)])


def _find_model_cfg(model_id: str) -> ModelEntry:
    try:
        cfg = load_models_config(Path("configs/models.yaml"))
        for m in cfg.models:
            if m.id == model_id:
                return m
    except Exception:
        pass
    return ModelEntry(id=model_id, provider="openai_compat", api_model=model_id)


@router.get("/items")
async def list_items(
    skill_id: str | None = Query(default=None),
    persona: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    store: BuildStore = Depends(get_store),
) -> list[dict[str, Any]]:
    """List public item summaries in the active build store."""
    out: list[dict[str, Any]] = []
    for item in store.list_items():
        if skill_id and item.skill_id.value != skill_id:
            continue
        if persona and item.persona.value != persona:
            continue
        out.append(PublicItem.from_item(item).model_dump())
        if len(out) >= limit:
            break
    return out


@router.get("/items/{item_id}")
async def get_item(
    item_id: str,
    reveal: bool = Query(default=False),
    store: BuildStore = Depends(get_store),
) -> dict[str, Any]:
    validate_id(item_id, "item_id")
    item = store.get_item(item_id)
    if item is None:
        raise not_found(f"item {item_id} not found", {"item_id": item_id})
    if reveal:
        return item.model_dump()
    return PublicItem.from_item(item).model_dump()


@router.get("/items/{item_id}/overlay")
async def get_overlay(
    item_id: str,
    store: BuildStore = Depends(get_store),
) -> FileResponse:
    validate_id(item_id, "item_id")
    path = store.overlay_path(item_id)
    if path is None:
        raise not_found(f"overlay for item {item_id} not found", {"item_id": item_id})
    return FileResponse(path=path, media_type="image/png")


@router.get("/items/{item_id}/proof", response_model=ProofResponse)
async def get_proof(
    item_id: str,
    store: BuildStore = Depends(get_store),
) -> ProofResponse:
    validate_id(item_id, "item_id")
    item = store.get_item(item_id)
    if item is None:
        raise not_found(f"item {item_id} not found", {"item_id": item_id})

    all_baselines = store.load_baselines()
    skill_baselines: dict[str, Any] = {}
    for bname, bdata in all_baselines.items():
        if isinstance(bdata, dict) and "by_skill" in bdata:
            sdata = bdata["by_skill"].get(item.skill_id.value)
            if sdata is not None:
                skill_baselines[bname] = sdata
        elif isinstance(bdata, dict):
            skill_baselines[bname] = bdata

    audit_summary = store.load_audit_summary()
    in_sample = item.item_id in set(audit_summary.get("item_ids", []))

    return ProofResponse(
        gates={k: v.model_dump() for k, v in item.gates.items()},
        oracle=item.oracle.model_dump(),
        shortcut=item.shortcut.model_dump() if item.shortcut is not None else None,
        baselines=skill_baselines,
        audit={"in_sample": in_sample},
    )


@router.post("/items/{item_id}/ask", response_model=AskResult)
async def ask(
    item_id: str,
    req: AskRequest,
    request: Request,
    store: BuildStore = Depends(get_store),
    replay_store: ReplayStore = Depends(get_replay),
    limiter: RateLimiter = Depends(get_rate_limiter),
    app_mode: Literal["live", "replay"] = Depends(get_app_mode),
) -> AskResult:
    validate_id(item_id, "item_id")
    item = store.get_item(item_id)
    if item is None:
        raise not_found(f"item {item_id} not found", {"item_id": item_id})

    if app_mode == "replay" and req.mode == "live":
        raise mode_not_supported("live ask is not supported in replay mode")

    effective_mode: Literal["auto", "live", "replay"] = (
        "replay" if app_mode == "replay" else req.mode
    )

    will_try_live = effective_mode == "live" or (
        effective_mode == "auto"
        and replay_store.get(item.item_id, req.model_id, req.prompt_variant) is None
    )
    if will_try_live:
        client_ip = request.client.host if request.client else "unknown"
        limiter.check(client_ip)

    settings = get_settings()
    model_cfg = _find_model_cfg(req.model_id)
    cache = LLMCache(settings.data_dir / "cache" / "llm.sqlite")
    budget = BudgetGuard(max_usd=settings.max_usd)

    try:
        resp = await ask_one(
            item,
            model_cfg,
            req.prompt_variant,
            mode=effective_mode,
            build_dir=store.item_root(item.item_id),
            replay_store=replay_store,
            cache=cache,
            budget=budget,
        )
    except MissingCredentials as exc:
        raise model_unavailable(str(exc), {"model_id": req.model_id}) from exc
    except BudgetExceeded as exc:
        raise budget_exceeded(str(exc)) from exc
    except Exception as exc:
        if effective_mode == "replay":
            raise model_unavailable(
                f"no replay entry for {item_id} / {req.model_id}",
                {"item_id": item_id, "model_id": req.model_id},
            ) from exc
        raise model_unavailable(str(exc), {"model_id": req.model_id}) from exc

    scene = store.get_scene(item.scene_id)
    sc = score_response(item, scene, resp)
    return AskResult(
        item_id=item.item_id,
        model_id=resp.model_id,
        prompt_variant=resp.prompt_variant,
        source=resp.source,
        parsed=resp.parsed,
        parse_ok=resp.parse_ok,
        format_failure=resp.format_failure,
        correct=sc.correct,
        score_value=sc.score_value,
        severity=sc.severity,
        failure_modes=sc.failure_modes,
        gold=item.answer,
        latency_ms=resp.latency_ms,
    )


@router.post("/items/{item_id}/score", response_model=ScoreResult)
async def score_manual(
    item_id: str,
    req: ScoreRequest,
    store: BuildStore = Depends(get_store),
) -> ScoreResult:
    validate_id(item_id, "item_id")
    item = store.get_item(item_id)
    if item is None:
        raise not_found(f"item {item_id} not found", {"item_id": item_id})
    scene = store.get_scene(item.scene_id)
    synth_resp = Response(
        run_id="manual",
        item_id=item.item_id,
        model_id="manual",
        provider="manual",
        prompt_variant="p1",
        raw_text=str(req.answer),
        parsed={"answer": req.answer},
        parse_ok=True,
        format_failure=False,
        latency_ms=0,
        cache_key="manual",
        source="live",
        ts="1970-01-01T00:00:00Z",
    )
    sc = score_response(item, scene, synth_resp)
    return ScoreResult(
        correct=sc.correct,
        score_value=sc.score_value,
        severity=sc.severity,
        gold=item.answer,
        failure_modes=sc.failure_modes,
    )
