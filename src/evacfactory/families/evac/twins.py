"""Metamorphic twin builders (flip, dist, abl, abl_ctrl)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from evacfactory.core.constants import ANS_CBD
from evacfactory.core.schemas import (
    Edit,
    Item,
    OracleResult,
    Patch,
    Question,
    SceneSpec,
    SkillId,
    Variant,
)
from evacfactory.families.evac.edits import apply_edit
from evacfactory.families.evac.oracle.possible_worlds import (
    answers_across_states,
    decisive_elements,
    irrelevant_elements,
)
from evacfactory.families.evac.questions.base import BaseSkill


@dataclass
class TwinResult:
    variant: Variant
    scene: SceneSpec
    item: Item


def _question_from_item(item: Item) -> Question:
    return Question(
        skill_id=item.skill_id,
        persona=item.persona,
        question_text=item.question_text,
        answer_type=item.answer_type,
        options=item.options,
    )


def _clone_item(
    orig: Item,
    twin_scene: SceneSpec,
    variant: Variant,
    answer: Any,
    answer_aux: dict[str, Any] | None = None,
    evidence_elems: list[str] | None = None,
) -> Item:
    item_id = f"{orig.group_id}-{variant.value}"
    return orig.model_copy(
        update={
            "item_id": item_id,
            "scene_id": twin_scene.scene_id,
            "parent_scene_id": orig.scene_id,
            "variant": variant,
            "answer": answer,
            "answer_aux": {
                **(answer_aux if answer_aux is not None else orig.answer_aux),
                "orig_answer": orig.answer,
            },
            "evidence": orig.evidence.model_copy(
                update={
                    "elements": evidence_elems
                    if evidence_elems is not None
                    else orig.evidence.elements
                }
            ),
            "oracle": OracleResult(o1_answer=answer),
            "gates": {},
            "twins": {},
            "variants_missing": [],
        }
    )


def make_flip(
    scene: SceneSpec,
    orig: Item,
    skill: BaseSkill,
    rng: Any,
    qidx: int = 1,
) -> TwinResult | None:
    """Construct a minimal `flip` twin that changes the gold answer."""
    _ = rng
    q = _question_from_item(orig)
    edits: list[Edit] = []
    if orig.skill_id == SkillId.SK08_ORIENTATION:
        edits.append(Edit(type="rotate_north", target_id=None, to=((scene.north_deg + 90) % 360)))
    elif orig.skill_id == SkillId.SK09_LEGEND_COUNT:
        exts = [m for m in scene.markers if m.kind.value == "extinguisher"]
        if exts:
            edits.append(Edit(type="remove_marker", target_id=exts[0].id))
        else:
            edits.append(Edit(type="add_marker", target_id=scene.rooms[0].id))
    else:
        for d in sorted(scene.doors, key=lambda x: x.id):
            if d.kind == "opening":
                continue
            edits.append(
                Edit(
                    type="toggle_blocked", target_id=d.id, from_val=d.blocked, to_val=not d.blocked
                )
            )

    for ed in edits:
        ts = apply_edit(scene, ed, variant=Variant.FLIP, qidx=qidx)
        if skill.preconditions(ts):
            continue
        new_gold = skill.solve(ts, q)
        if new_gold.answer != orig.answer:
            return TwinResult(
                variant=Variant.FLIP,
                scene=ts,
                item=_clone_item(
                    orig,
                    ts,
                    Variant.FLIP,
                    new_gold.answer,
                    new_gold.answer_aux,
                    new_gold.evidence.elements,
                ),
            )
    return None


def make_dist(
    scene: SceneSpec,
    orig: Item,
    skill: BaseSkill,
    rng: Any,
    qidx: int = 1,
) -> TwinResult | None:
    """Construct a `dist` twin with an irrelevant edit that preserves gold."""
    _ = rng
    q = _question_from_item(orig)
    for ed in (
        Edit(type="shuffle_clutter", target_id=None),
        Edit(type="restyle_labels", target_id=None),
    ):
        ts = apply_edit(scene, ed, variant=Variant.DIST, qidx=qidx)
        if skill.preconditions(ts):
            continue
        new_gold = skill.solve(ts, q)
        if new_gold.answer == orig.answer:
            return TwinResult(
                variant=Variant.DIST,
                scene=ts,
                item=_clone_item(orig, ts, Variant.DIST, orig.answer),
            )
    return None


def make_abl(
    scene: SceneSpec,
    orig: Item,
    skill: BaseSkill,
    rng: Any,
    qidx: int = 1,
) -> TwinResult | None:
    """Construct an `abl` twin by patching a decisive element (gold = ANS_CBD)."""
    _ = rng
    if not skill.ablation_supported:
        return None
    q = _question_from_item(orig)
    decs = decisive_elements(skill, scene, q)
    if not decs:
        return None
    target = decs[0]
    ts = scene.model_copy(deep=True)
    ts.parent_scene_id = scene.scene_id
    ts.variant = Variant.ABL
    ts.scene_id = f"{scene.scene_id}-q{qidx:02d}-abl"
    ts.patch = Patch(element_id=target, margin_cells=2)
    ev = list(orig.evidence.elements)
    if target not in ev:
        ev.append(target)
    return TwinResult(
        variant=Variant.ABL,
        scene=ts,
        item=_clone_item(orig, ts, Variant.ABL, ANS_CBD, evidence_elems=ev),
    )


def make_abl_ctrl(
    scene: SceneSpec,
    orig: Item,
    skill: BaseSkill,
    rng: Any,
    qidx: int = 1,
) -> TwinResult | None:
    """Construct an `abl_ctrl` twin by patching an irrelevant element (gold = orig.answer)."""
    _ = rng
    if not skill.ablation_supported:
        return None
    q = _question_from_item(orig)
    irrels = irrelevant_elements(skill, scene, q)
    if not irrels:
        return None
    for target in irrels:
        states = answers_across_states(skill, scene, q, target)
        if len(states) == 1:
            ts = scene.model_copy(deep=True)
            ts.parent_scene_id = scene.scene_id
            ts.variant = Variant.ABL_CTRL
            ts.scene_id = f"{scene.scene_id}-q{qidx:02d}-abl_ctrl"
            ts.patch = Patch(element_id=target, margin_cells=2)
            return TwinResult(
                variant=Variant.ABL_CTRL,
                scene=ts,
                item=_clone_item(orig, ts, Variant.ABL_CTRL, orig.answer),
            )
    return None


def build_twins(
    scene: SceneSpec,
    orig: Item,
    skill: BaseSkill,
    rng: Any,
    qidx: int = 1,
) -> dict[Variant, TwinResult]:
    """Build all supported twin variants for `(scene, orig, skill)`."""
    out: dict[Variant, TwinResult] = {}
    for var, fn in (
        (Variant.FLIP, make_flip),
        (Variant.DIST, make_dist),
        (Variant.ABL, make_abl),
        (Variant.ABL_CTRL, make_abl_ctrl),
    ):
        res = fn(scene, orig, skill, rng, qidx=qidx)
        if res is not None:
            out[var] = res
            orig.twins[var.value] = res.item.item_id
        else:
            orig.twins[var.value] = None
            if var.value not in orig.variants_missing:
                orig.variants_missing.append(var.value)
    return out
