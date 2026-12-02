"""Shared helpers and BaseSkill for Evac Tier-0/1 question skills."""

from __future__ import annotations

import math
from typing import Any

from evacfactory.core.constants import ANS_CBD, ANS_NO_EXIT, MARGIN_ABS_M, MARGIN_REL
from evacfactory.core.schemas import (
    AnswerType,
    Evidence,
    Gold,
    MarkerKind,
    Persona,
    Question,
    SceneSpec,
    Severity,
    SkillId,
)
from evacfactory.families.evac.oracle.graph import (
    best_route,
    exit_distances,
    route_rooms,
)


def normalise_label(text: Any) -> str:
    """Trim, casefold, and collapse internal whitespace."""
    return " ".join(str(text).strip().casefold().split())


def margin_ok(distances: list[float]) -> bool:
    """Check G03 margin rule on finite exit distances."""
    finite = sorted(d for d in distances if math.isfinite(d))
    if len(finite) <= 1:
        return True
    best, runner_up = finite[0], finite[1]
    return best + max(MARGIN_ABS_M, MARGIN_REL * best) <= runner_up + 1e-9


class BaseSkill:
    skill_id: SkillId
    answer_type: AnswerType
    tier: int = 0
    ablation_supported: bool = True
    persona: Persona = Persona.DEFAULT
    severity_rule: str = "exit_choice"

    def preconditions(self, scene: SceneSpec) -> list[str]:
        return []

    def force_answer(self, scene: SceneSpec, target_class: str, rng: Any) -> SceneSpec | None:
        return None

    def build_question(self, scene: SceneSpec, rng: Any) -> Question:
        raise NotImplementedError

    def solve(self, scene: SceneSpec, question: Question) -> Gold:
        raise NotImplementedError

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        raise NotImplementedError

    @staticmethod
    def label(scene: SceneSpec, room_id: str) -> str:
        for r in scene.rooms:
            if r.id == room_id:
                return r.label
        return room_id

    @staticmethod
    def exit_options(
        scene: SceneSpec,
        rng: Any,
        *,
        include_no_exit: bool = True,
    ) -> list[str]:
        opts = sorted(
            {f"Exit {d.exit_label}" for d in scene.doors if d.b == "OUT" and d.exit_label}
        )
        if include_no_exit:
            opts.append(ANS_NO_EXIT)
        opts.append(ANS_CBD)
        perm = rng.permutation(len(opts))
        return [opts[int(i)] for i in perm]

    @staticmethod
    def evidence_for_route(scene: SceneSpec, door_path: list[str]) -> list[str]:
        elems: list[str] = []
        seen: set[str] = set()
        for rid in route_rooms(scene, door_path):
            if rid not in seen:
                elems.append(rid)
                seen.add(rid)
        for did in door_path:
            if did not in seen:
                elems.append(did)
                seen.add(did)
        if not elems:
            for m in scene.markers:
                if m.kind == MarkerKind.YOU_ARE_HERE:
                    elems.append(m.room_id)
                    break
        return elems

    @staticmethod
    def score_exit_choice(
        gold: Gold,
        pred: Any,
        options: list[str] | None,
        scene: SceneSpec | None = None,
        persona: Persona = Persona.DEFAULT,
    ) -> tuple[bool, float, Severity | None]:
        if not isinstance(pred, str):
            return False, 0.0, Severity.CRITICAL
        norm_pred = normalise_label(pred)
        norm_gold = normalise_label(gold.answer)
        if options is not None:
            valid_norms = {normalise_label(o) for o in options}
            if norm_pred not in valid_norms:
                return False, 0.0, Severity.CRITICAL
        if norm_pred == norm_gold:
            return True, 1.0, None
        if gold.answer == ANS_CBD or gold.answer == ANS_NO_EXIT:
            return False, 0.0, Severity.CRITICAL
        if norm_pred == normalise_label(ANS_CBD) or norm_pred == normalise_label(ANS_NO_EXIT):
            return False, 0.0, Severity.MAJOR
        if scene is not None and norm_pred.startswith("exit "):
            lbl = pred.strip().split()[-1].upper()
            dists = exit_distances(scene, persona=persona)
            pred_d = dists.get(lbl, math.inf)
            if not math.isfinite(pred_d):
                return False, 0.0, Severity.CRITICAL
            gold_d = gold.answer_aux.get("optimal_length_m")
            if (
                isinstance(gold_d, (int, float))
                and gold_d > 0
                and (pred_d >= 1.25 * float(gold_d) or pred_d >= float(gold_d) + 10.0)
            ):
                return False, 0.0, Severity.MAJOR
            return False, 0.0, Severity.MINOR
        return False, 0.0, Severity.MAJOR

    @staticmethod
    def solve_nearest_exit(
        scene: SceneSpec,
        persona: Persona,
    ) -> Gold:
        dists = exit_distances(scene, persona=persona)
        finite = [(d, lbl) for lbl, d in dists.items() if math.isfinite(d)]
        if not finite:
            start_room = next(
                (m.room_id for m in scene.markers if m.kind == MarkerKind.YOU_ARE_HERE),
                "",
            )
            ev = [start_room] if start_room else []
            return Gold(
                answer=ANS_NO_EXIT,
                answer_aux={"optimal_length_m": None, "route_rooms": 0},
                evidence=Evidence(elements=ev, min_visibility=1.0),
            )
        finite.sort(key=lambda x: (x[0], x[1]))
        best_d, best_lbl = finite[0]
        door_path = best_route(scene, persona, best_lbl)
        r_rooms = route_rooms(scene, door_path)
        return Gold(
            answer=f"Exit {best_lbl}",
            answer_aux={
                "optimal_length_m": round(best_d, 1),
                "route_rooms": len(r_rooms),
                "all_distances": {
                    k: (round(v, 3) if math.isfinite(v) else None) for k, v in dists.items()
                },
            },
            evidence=Evidence(
                elements=BaseSkill.evidence_for_route(scene, door_path),
                min_visibility=1.0,
            ),
        )
