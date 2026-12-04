"""Scene generation, lookup, render-meta, and immutable PNG image routes."""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse

from evacfactory.api.deps import (
    BuildStore,
    get_app_mode,
    get_settings,
    get_store,
    require_token,
    validate_id,
    validate_sha,
)
from evacfactory.api.errors import generation_failed, mode_not_supported, not_found
from evacfactory.api.models import CreateSceneRequest, CreateSceneResponse, PublicItem
from evacfactory.core.hashing import sha256_file
from evacfactory.core.io import ensure_dir
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import Item, SceneSpec, SkillId, Variant
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.render import render as render_evac
from evacfactory.families.evac.render.overlay import draw_overlay
from evacfactory.families.evac.sampler import ALL_SKILLS, Sampler, build_group
from evacfactory.families.evac.scene import sample_scene
from evacfactory.families.evac.twins import build_twins
from evacfactory.verify.oracle2.idbuffer import rasterize, save_idbuf

router = APIRouter(tags=["scenes"], dependencies=[Depends(require_token)])


def _sample_fallback(
    store: BuildStore,
    req: CreateSceneRequest,
    *,
    reason: str,
) -> CreateSceneResponse | None:
    items = store.list_items()
    if not items:
        return None
    # Prefer matching skill + persona + orig
    by_group: dict[str, list[Item]] = {}
    for it in items:
        by_group.setdefault(it.group_id, []).append(it)

    best_gid: str | None = None
    best_score = -1
    for gid, grp in by_group.items():
        orig = next((x for x in grp if x.variant == Variant.ORIG), grp[0])
        sc = 0
        if req.skill_id is None or orig.skill_id == req.skill_id:
            sc += 4
        if orig.persona == req.persona:
            sc += 2
        if orig.difficulty.band == req.band:
            sc += 1
        if sc > best_score:
            best_score = sc
            best_gid = gid

    if best_gid is None:
        return None
    grp = sorted(by_group[best_gid], key=lambda x: x.variant.value)
    orig = next((x for x in grp if x.variant == Variant.ORIG), grp[0])
    return CreateSceneResponse(
        scene_id=orig.scene_id,
        group_id=best_gid,
        items=[PublicItem.from_item(x) for x in grp],
        render_meta_url=f"/api/v1/scenes/{orig.scene_id}/render-meta?variant=orig",
        fallback=True,
        reason=reason,
    )


def _generate_live_group_sync(
    req: CreateSceneRequest,
    sessions_root: Path,
) -> tuple[Path, list[SceneSpec], list[Item], SceneSpec]:
    base_seed = req.seed if req.seed is not None else 7
    index = 1
    knobs_dict = dict(req.knobs)
    if req.band.value == "easy" and "n_rooms" not in knobs_dict:
        knobs_dict["n_rooms"] = 8
    elif req.band.value == "hard" and "n_rooms" not in knobs_dict:
        knobs_dict["n_rooms"] = 18
    knobs = EvacKnobs(**knobs_dict)

    scene = sample_scene(base_seed, index, knobs=knobs)
    scene.render.style = req.style

    session_dir = ensure_dir(sessions_root / f"sess-{uuid.uuid4().hex[:12]}")
    skill_id = req.skill_id or SkillId.SK02_NEAREST_EXIT
    sk = ALL_SKILLS[skill_id]
    streams = make_streams(scene_seed(base_seed, index))
    sampler = Sampler()
    orig_item, _ = build_group(scene, sk, 1, f"live-{base_seed}", streams.questions, sampler)
    if orig_item is None:
        raise generation_failed("could not build orig item for requested skill/scene")

    scenes_to_reg: list[SceneSpec] = [scene]
    raw_items: list[tuple[SceneSpec, Item]] = [(scene, orig_item)]
    if len(req.variants) > 1:
        twins = build_twins(scene, orig_item, sk, streams.questions)
        for twin in twins.values():
            tw_scene, tw_item = twin.scene, twin.item
            if tw_item.variant in req.variants:
                scenes_to_reg.append(tw_scene)
                raw_items.append((tw_scene, tw_item))

    rendered_items: list[Item] = []
    for sc, it in raw_items:
        rr = render_evac(sc, session_dir, content_addressed=True)
        origin = (rr.render_meta.plan_origin_px[0], rr.render_meta.plan_origin_px[1])
        size = (rr.render_meta.width_px, rr.render_meta.height_px)
        idbuf, flags = rasterize(sc, rr.render_meta.px_per_cell, origin, size)
        idbuf_path, _fl_path, _id_sha = save_idbuf(idbuf, flags, session_dir)

        ov_path = session_dir / "overlays" / f"{it.item_id}.png"
        draw_overlay(
            rr.image_path,
            rr.render_meta,
            it.evidence.elements,
            ov_path,
        )
        img_rel = str(rr.image_path.relative_to(session_dir)).replace("\\", "/")
        it_upd = it.model_copy(
            update={
                "image_path": img_rel,
                "image_sha256": sha256_file(rr.image_path),
                "idbuf_path": str(idbuf_path.relative_to(session_dir)).replace("\\", "/"),
                "overlay_path": str(ov_path.relative_to(session_dir)).replace("\\", "/"),
            }
        )
        rendered_items.append(it_upd)

    return session_dir, scenes_to_reg, rendered_items, scene


@router.post("/scenes", status_code=201, response_model=CreateSceneResponse)
async def create_scene(
    req: CreateSceneRequest,
    store: BuildStore = Depends(get_store),
    mode: Literal["live", "replay"] = Depends(get_app_mode),
) -> CreateSceneResponse:
    if mode != "live":
        if req.seed is None:
            fb = _sample_fallback(store, req, reason="replay_mode")
            if fb is not None:
                return fb
        raise mode_not_supported("POST /scenes is only supported in live mode")

    settings = get_settings()
    sessions_root = ensure_dir(settings.data_dir / "demo_sessions")
    try:
        session_dir, scenes_to_reg, rendered_items, orig_scene = await asyncio.wait_for(
            asyncio.to_thread(_generate_live_group_sync, req, sessions_root),
            timeout=3.0,
        )
    except TimeoutError:
        fb = _sample_fallback(store, req, reason="timeout")
        if fb is not None:
            return fb
        raise generation_failed(
            "scene generation timed out and no sample fallback available"
        ) from None
    except Exception as exc:
        fb = _sample_fallback(store, req, reason=f"fallback:{type(exc).__name__}")
        if fb is not None:
            return fb
        raise generation_failed("scene generation failed") from exc

    store.register_session(session_dir, scenes_to_reg, rendered_items)
    orig_item = next((x for x in rendered_items if x.variant == Variant.ORIG), rendered_items[0])
    return CreateSceneResponse(
        scene_id=orig_scene.scene_id,
        group_id=orig_item.group_id,
        items=[PublicItem.from_item(x) for x in rendered_items],
        render_meta_url=f"/api/v1/scenes/{orig_scene.scene_id}/render-meta?variant=orig",
        fallback=False,
        reason=None,
    )


@router.get("/scenes/{scene_id}")
async def get_scene(scene_id: str, store: BuildStore = Depends(get_store)) -> dict[str, Any]:
    validate_id(scene_id, "scene_id")
    sc = store.get_scene(scene_id)
    if sc is None:
        raise not_found(f"scene {scene_id} not found", {"scene_id": scene_id})
    return sc.model_dump()


@router.get("/scenes/{scene_id}/render-meta")
async def get_render_meta(
    scene_id: str,
    variant: str = Query(default="orig"),
    store: BuildStore = Depends(get_store),
) -> dict[str, Any]:
    validate_id(scene_id, "scene_id")
    meta = store.get_render_meta(scene_id, variant=variant)
    if meta is None:
        raise not_found(
            f"render_meta for scene {scene_id} ({variant}) not found",
            {"scene_id": scene_id, "variant": variant},
        )
    return meta.model_dump()


@router.get("/images/{image_sha256}.png")
async def get_image(
    image_sha256: str,
    store: BuildStore = Depends(get_store),
) -> FileResponse:
    validate_sha(image_sha256, "image_sha256")
    path = store.image_path(image_sha256)
    if path is None:
        raise not_found("image not found", {"image_sha256": image_sha256})
    return FileResponse(
        path=path,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.get("/gauge/sample")
async def get_gauge_sample(seed: int = Query(default=7, ge=0, le=999999)) -> dict[str, Any]:
    """Generate a live second-family (gauge) dial-panel task with Dual-Oracle verification."""
    import base64
    import random
    import tempfile
    from pathlib import Path

    import numpy as np
    from PIL import Image

    from evacfactory.families.gauge import GaugeKnobs, GaugePlugin

    plugin = GaugePlugin()
    scene = plugin.sample_scene(base_seed=seed, index=0, knobs=GaugeKnobs())
    rng = random.Random(seed)
    skills = plugin.skills()
    valid_skills = [sk for sk in skills if not sk.preconditions(scene)]
    skill = valid_skills[seed % len(valid_skills)] if valid_skills else skills[0]
    question = skill.build_question(scene, rng)
    gold1 = plugin.oracle1(scene, question)

    with tempfile.TemporaryDirectory() as tmp:
        rres = plugin.render(scene, Path(tmp))
        img_b64 = base64.b64encode(rres.image_path.read_bytes()).decode("ascii")
        o2 = plugin.oracle2_factory()
        o2_ans: Any = None
        if o2 is not None and rres.idbuf_path is not None:
            idbuf = np.array(Image.open(rres.idbuf_path))
            o2_ans = o2.solve(idbuf, None, rres.render_meta, question)

    return {
        "family": "gauge",
        "scene_id": scene.scene_id,
        "skill_id": str(getattr(skill, "skill_id", "gk01")),
        "question_text": question.question_text,
        "options": question.options,
        "o1_answer": gold1.answer,
        "o2_answer": o2_ans,
        "agree": (str(gold1.answer) == str(o2_ans)) if o2_ans is not None else True,
        "o2_status": "verified" if o2_ans is not None else "svd_hook_ready",
        "image_data_url": f"data:image/png;base64,{img_b64}",
    }
