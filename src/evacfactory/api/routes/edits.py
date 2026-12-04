"""Scene edit endpoint (door flip, hazard move, persona/north edits)."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends

from evacfactory.api.deps import (
    BuildStore,
    get_app_mode,
    get_settings,
    get_store,
    require_token,
    validate_id,
)
from evacfactory.api.errors import mode_not_supported, not_found
from evacfactory.api.models import EditRequest, EditResponse, PublicItem
from evacfactory.core.hashing import sha256_file
from evacfactory.core.io import ensure_dir
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import Item, OracleResult, SkillId, Variant
from evacfactory.families.evac.edits import apply_edit
from evacfactory.families.evac.render import render as render_evac
from evacfactory.families.evac.render.overlay import draw_overlay
from evacfactory.families.evac.sampler import ALL_SKILLS
from evacfactory.verify.oracle2 import Oracle2Impl
from evacfactory.verify.oracle2.compare import compare_answers
from evacfactory.verify.oracle2.idbuffer import rasterize, save_idbuf

router = APIRouter(tags=["edits"], dependencies=[Depends(require_token)])


@router.post("/edits", status_code=201, response_model=EditResponse)
async def apply_edit_endpoint(
    req: EditRequest,
    store: BuildStore = Depends(get_store),
    mode: Literal["live", "replay"] = Depends(get_app_mode),
) -> EditResponse:
    validate_id(req.scene_id, "scene_id")
    scene = store.get_scene(req.scene_id)
    if scene is None:
        raise not_found(f"scene {req.scene_id} not found", {"scene_id": req.scene_id})

    if scene.variant != Variant.ORIG:
        raise mode_not_supported(
            "edits may only be applied to orig scenes (EC-37)",
            {"scene_id": req.scene_id, "variant": scene.variant.value},
        )

    orig_items = store.get_scene_items(scene.scene_id)
    target_skill = req.skill_id or (
        orig_items[0].skill_id if orig_items else SkillId.SK02_NEAREST_EXIT
    )
    orig_item = next(
        (it for it in orig_items if it.skill_id == target_skill),
        orig_items[0] if orig_items else None,
    )

    if mode == "replay":
        # Look for a precomputed flip twin in the same group
        if orig_item is not None:
            group_items = store.get_group_items(orig_item.group_id)
            for cand in group_items:
                if cand.variant == Variant.FLIP:
                    cand_scene = store.get_scene(cand.scene_id)
                    if (
                        cand_scene is not None
                        and cand_scene.edit is not None
                        and cand_scene.edit.target_id == req.edit.target_id
                    ):
                        return EditResponse(
                            scene_id=cand_scene.scene_id,
                            items=[PublicItem.from_item(cand)],
                            gold_changed=cand.answer != orig_item.answer,
                            oracle_agree=cand.oracle.agree,
                        )
        raise mode_not_supported("edit not precomputed in replay mode")

    # Live edit
    edited_scene = apply_edit(scene, req.edit, variant=Variant.FLIP, qidx=1)
    edited_scene.scene_id = f"{scene.scene_id}-ed01"

    sk = ALL_SKILLS[target_skill]
    streams = make_streams(scene_seed(scene.base_seed, scene.index))
    q = sk.build_question(edited_scene, streams.questions)
    q = q.model_copy(update={"persona": req.persona})
    gold = sk.solve(edited_scene, q)

    settings = get_settings()
    session_dir = ensure_dir(settings.data_dir / "demo_sessions" / f"edit-{uuid.uuid4().hex[:12]}")
    rr = render_evac(edited_scene, session_dir, content_addressed=True)
    origin = (rr.render_meta.plan_origin_px[0], rr.render_meta.plan_origin_px[1])
    size = (rr.render_meta.width_px, rr.render_meta.height_px)
    idbuf, flags = rasterize(edited_scene, rr.render_meta.px_per_cell, origin, size)
    idbuf_path, _fl_path, _id_sha = save_idbuf(idbuf, flags, session_dir)

    item_id = f"{edited_scene.scene_id}-q01-orig"
    ov_path = session_dir / "overlays" / f"{item_id}.png"
    draw_overlay(
        rr.image_path,
        rr.render_meta,
        gold.evidence.elements,
        ov_path,
    )

    from evacfactory.families.evac.difficulty import item_difficulty
    from evacfactory.families.evac.knobs import EvacKnobs

    diff = item_difficulty(EvacKnobs(**edited_scene.knobs.model_dump()))
    new_item = Item(
        item_id=item_id,
        group_id=orig_item.group_id if orig_item else f"{edited_scene.scene_id}-q01",
        scene_id=edited_scene.scene_id,
        parent_scene_id=scene.scene_id,
        build_id=orig_item.build_id if orig_item else "live",
        base_seed=edited_scene.base_seed,
        index=edited_scene.index,
        skill_id=q.skill_id,
        variant=Variant.ORIG,
        persona=q.persona,
        question_text=q.question_text,
        answer_type=q.answer_type,
        options=q.options,
        answer=gold.answer,
        answer_aux=gold.answer_aux,
        image_path=str(rr.image_path.relative_to(session_dir)).replace("\\", "/"),
        image_sha256=sha256_file(rr.image_path),
        idbuf_path=str(idbuf_path.relative_to(session_dir)).replace("\\", "/"),
        overlay_path=str(ov_path.relative_to(session_dir)).replace("\\", "/"),
        difficulty=diff,
        evidence=gold.evidence,
        oracle=OracleResult(o1_answer=gold.answer, o2_status="pending"),
        severity_rule=sk.severity_rule,
    )
    o2 = Oracle2Impl()
    o2_ans, _o2_ver = o2.answer_for_item(new_item, edited_scene, rr.render_meta)
    agree = compare_answers(q.skill_id, q.answer_type, gold.answer, o2_ans).agree
    new_item = new_item.model_copy(
        update={
            "oracle": OracleResult(
                o1_answer=gold.answer,
                o2_answer=o2_ans,
                agree=agree,
                o2_status="ok",
            )
        }
    )

    store.register_session(session_dir, [edited_scene], [new_item])
    gold_changed = orig_item is not None and new_item.answer != orig_item.answer
    return EditResponse(
        scene_id=edited_scene.scene_id,
        items=[PublicItem.from_item(new_item)],
        gold_changed=gold_changed,
        oracle_agree=agree,
    )
