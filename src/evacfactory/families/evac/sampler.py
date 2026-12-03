"""Stratified skill sampler, quota/decoy enforcement, and Item builder."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from evacfactory.core.constants import ANS_NO_EXIT, MARGIN_ABS_M, MARGIN_REL
from evacfactory.core.schemas import (
    AnswerType,
    Band,
    GateResult,
    Item,
    OracleResult,
    SceneSpec,
    Shortcut,
    SkillId,
    Variant,
)
from evacfactory.core.version import git_short_hash
from evacfactory.families.evac.difficulty import item_difficulty
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.oracle.graph import euclid_nearest_exit, exit_distances
from evacfactory.families.evac.questions.base import BaseSkill, margin_ok
from evacfactory.families.evac.questions.sk01_reachability import Sk01Reachability
from evacfactory.families.evac.questions.sk02_nearest_exit import Sk02NearestExit
from evacfactory.families.evac.questions.sk03_distance import Sk03Distance
from evacfactory.families.evac.questions.sk04_cutoff_set import Sk04CutoffSet
from evacfactory.families.evac.questions.sk05_bottleneck import Sk05Bottleneck
from evacfactory.families.evac.questions.sk06_persona_route import Sk06PersonaRoute
from evacfactory.families.evac.questions.sk07_hazard_route import Sk07HazardRoute
from evacfactory.families.evac.questions.sk08_orientation import Sk08Orientation
from evacfactory.families.evac.questions.sk09_legend_count import Sk09LegendCount
from evacfactory.families.evac.questions.sk10_counterfactual import Sk10Counterfactual
from evacfactory.families.evac.questions.sk11_second_nearest import Sk11SecondNearest
from evacfactory.families.evac.questions.sk12_route_verify import Sk12RouteVerify

TIER0_SKILLS: dict[SkillId, BaseSkill] = {
    SkillId.SK01_REACHABILITY: Sk01Reachability(),
    SkillId.SK02_NEAREST_EXIT: Sk02NearestExit(),
    SkillId.SK04_CUTOFF_SET: Sk04CutoffSet(),
    SkillId.SK06_PERSONA_ROUTE: Sk06PersonaRoute(),
    SkillId.SK07_HAZARD_ROUTE: Sk07HazardRoute(),
}

ALL_SKILLS: dict[SkillId, BaseSkill] = {
    **TIER0_SKILLS,
    SkillId.SK03_DISTANCE: Sk03Distance(),
    SkillId.SK05_BOTTLENECK: Sk05Bottleneck(),
    SkillId.SK08_ORIENTATION: Sk08Orientation(),
    SkillId.SK09_LEGEND_COUNT: Sk09LegendCount(),
    SkillId.SK10_COUNTERFACTUAL: Sk10Counterfactual(),
    SkillId.SK11_SECOND_NEAREST: Sk11SecondNearest(),
    SkillId.SK12_ROUTE_VERIFY: Sk12RouteVerify(),
}


@dataclass
class Quotas:
    no_exit_cap: dict[SkillId, float] = field(
        default_factory=lambda: {
            SkillId.SK02_NEAREST_EXIT: 0.10,
            SkillId.SK06_PERSONA_ROUTE: 0.15,
            SkillId.SK07_HAZARD_ROUTE: 0.10,
        }
    )
    decoy_min: float = 0.50
    persona_sensitive_min: float = 0.50


class Sampler:
    """Tracks per-skill class counts, decoy rates, and persona sensitivity."""

    def __init__(self, quotas: Quotas | None = None) -> None:
        self.quotas = quotas or Quotas()
        self.counts: dict[SkillId, dict[str, int]] = {sid: {} for sid in TIER0_SKILLS}
        self.totals: dict[SkillId, int] = {sid: 0 for sid in TIER0_SKILLS}
        self.mh_totals: dict[SkillId, int] = {sid: 0 for sid in TIER0_SKILLS}
        self.mh_decoys: dict[SkillId, int] = {sid: 0 for sid in TIER0_SKILLS}
        self.sk06_sensitive: int = 0
        self.skipped: dict[SkillId, int] = {sid: 0 for sid in TIER0_SKILLS}

    def accept(
        self,
        skill_id: SkillId,
        gold_class: str,
        band: Band,
        euclid_differs: bool | None,
        persona_sensitive: bool | None,
    ) -> bool:
        total = self.totals[skill_id]
        cls_counts = self.counts[skill_id]

        # Cap ANS_NO_EXIT
        cap = self.quotas.no_exit_cap.get(skill_id)
        if (
            cap is not None
            and gold_class == ANS_NO_EXIT
            and total >= 5
            and (cls_counts.get(ANS_NO_EXIT, 0) + 1) / (total + 1) > cap
        ):
            self.skipped[skill_id] += 1
            return False

        # Balance Yes/No for sk01 after warm-up
        if skill_id == SkillId.SK01_REACHABILITY and total >= 6:
            other = "No" if gold_class == "Yes" else "Yes"
            if cls_counts.get(gold_class, 0) > cls_counts.get(other, 0) + 2:
                self.skipped[skill_id] += 1
                return False

        # Record accepted
        self.totals[skill_id] = total + 1
        cls_counts[gold_class] = cls_counts.get(gold_class, 0) + 1
        if band in (Band.MEDIUM, Band.HARD):
            self.mh_totals[skill_id] += 1
            if euclid_differs:
                self.mh_decoys[skill_id] += 1
        if skill_id == SkillId.SK06_PERSONA_ROUTE and persona_sensitive:
            self.sk06_sensitive += 1
        return True

    def stats(self) -> dict[str, Any]:
        return {
            "totals": {k.value: v for k, v in self.totals.items()},
            "counts": {k.value: v for k, v in self.counts.items()},
            "skipped": {k.value: v for k, v in self.skipped.items()},
        }


def plan_skills(scene: SceneSpec, rng: Any, tier: int = 0) -> list[SkillId]:
    """Select 2-4 compatible skills for `scene`."""
    pool = TIER0_SKILLS if tier == 0 else ALL_SKILLS
    compat: list[SkillId] = []
    for sid, skill in pool.items():
        if not skill.preconditions(scene):
            compat.append(sid)
    if len(compat) <= 4:
        return compat
    perm = rng.permutation(len(compat))
    k = min(4, max(2, len(compat)))
    return [compat[int(perm[i])] for i in range(k)]


def build_group(
    scene: SceneSpec,
    skill: BaseSkill,
    qidx: int,
    build_id: str,
    rng: Any,
    sampler: Sampler,
    image_path: str = "",
    image_sha256: str = "",
    idbuf_path: str = "",
    overlay_path: str = "",
) -> tuple[Item | None, str | None]:
    """Build an Item for `(scene, skill)`, enforcing preconditions, margin, and quotas."""
    if skill.preconditions(scene):
        return None, "PRECOND_FAIL"

    working_scene = scene

    question = skill.build_question(working_scene, rng)
    gold = skill.solve(working_scene, question)

    # G03 margin check for exit-choice skills
    margin_gate = GateResult(gate="G03_margin", passed=True, value=None, threshold=MARGIN_ABS_M)
    if skill.skill_id in (
        SkillId.SK02_NEAREST_EXIT,
        SkillId.SK06_PERSONA_ROUTE,
        SkillId.SK07_HAZARD_ROUTE,
    ):
        dists = list(exit_distances(working_scene, persona=skill.persona).values())
        finite = sorted(d for d in dists if math.isfinite(d))
        if len(finite) >= 2:
            gap = finite[1] - finite[0]
            thresh = max(MARGIN_ABS_M, MARGIN_REL * finite[0])
            ok = margin_ok(dists)
            margin_gate = GateResult(
                gate="G03_margin",
                passed=ok,
                value=round(gap, 3),
                threshold=round(thresh, 3),
                reason_code=None if ok else "MARGIN_FAIL",
            )
            if not ok:
                return None, "MARGIN_FAIL"

    ek = (
        working_scene.knobs
        if isinstance(working_scene.knobs, EvacKnobs)
        else EvacKnobs(**working_scene.knobs.model_dump())
    )
    route_rooms = gold.answer_aux.get("route_rooms")
    diff = item_difficulty(ek, route_rooms=route_rooms if isinstance(route_rooms, int) else None)

    euclid_lbl = euclid_nearest_exit(working_scene)
    euclid_str = f"Exit {euclid_lbl}" if euclid_lbl else None
    euclid_differs = (
        euclid_str is not None and gold.answer != euclid_str and gold.answer != ANS_NO_EXIT
    )
    persona_sens = gold.answer_aux.get("persona_sensitive")

    gold_class = str(len(gold.answer)) if skill.answer_type == AnswerType.SET else str(gold.answer)
    if not sampler.accept(skill.skill_id, gold_class, diff.band, euclid_differs, persona_sens):
        return None, "QUOTA_SKIP"

    group_id = f"{working_scene.scene_id}-q{qidx:02d}"
    item_id = f"{group_id}-orig"
    opts = question.options
    item = Item(
        item_id=item_id,
        group_id=group_id,
        scene_id=working_scene.scene_id,
        parent_scene_id=None,
        build_id=build_id,
        base_seed=working_scene.base_seed,
        index=working_scene.index,
        skill_id=skill.skill_id,
        variant=Variant.ORIG,
        persona=skill.persona,
        question_text=question.question_text,
        answer_type=question.answer_type,
        options=opts,
        answer=gold.answer,
        answer_aux=gold.answer_aux,
        image_path=image_path,
        image_sha256=image_sha256,
        idbuf_path=idbuf_path,
        overlay_path=overlay_path,
        difficulty=diff,
        evidence=gold.evidence,
        oracle=OracleResult(
            o1_answer=gold.answer,
            o2_answer=None,
            agree=True,
            o1_version=git_short_hash(),
            o2_status="not_implemented",
        ),
        gates={"G03_margin": margin_gate},
        shortcut=Shortcut(
            euclid_nearest=euclid_str,
            euclid_differs=euclid_differs,
            first_option=opts[0] if opts else None,
            last_option=opts[-1] if opts else None,
            majority_class=None,
        ),
        severity_rule=skill.severity_rule,
        tier=working_scene.tier,
        audited=working_scene.audited,
        generator_version=git_short_hash(),
        render_version=working_scene.render.style.value,
    )
    return item, None
