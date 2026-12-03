"""sk10_counterfactual: Shortest exit if a specified room becomes unusable due to fire."""

from __future__ import annotations

import math
from typing import Any

from evacfactory.core.constants import ANS_NO_EXIT
from evacfactory.core.schemas import (
    AnswerType,
    Evidence,
    Gold,
    MarkerKind,
    Persona,
    Question,
    Room,
    RoomKind,
    SceneSpec,
    Severity,
    SkillId,
)
from evacfactory.families.evac.oracle.graph import (
    Overrides,
    best_route,
    exit_distances,
    route_rooms,
)
from evacfactory.families.evac.questions.base import BaseSkill
from evacfactory.families.evac.questions.paraphrase import render_question


class Sk10Counterfactual(BaseSkill):
    skill_id = SkillId.SK10_COUNTERFACTUAL
    answer_type = AnswerType.CHOICE
    tier = 1
    ablation_supported = True
    persona = Persona.DEFAULT
    severity_rule = "exit_choice"

    @staticmethod
    def _candidate_targets(scene: SceneSpec) -> list[Room]:
        sm = next((m for m in scene.markers if m.kind == MarkerKind.YOU_ARE_HERE), None)
        start_rid = sm.room_id if sm else None
        return [
            r
            for r in sorted(scene.rooms, key=lambda x: x.id)
            if r.kind in (RoomKind.ROOM, RoomKind.LOBBY) and r.hazard is None and r.id != start_rid
        ]

    def preconditions(self, scene: SceneSpec) -> list[str]:
        n_haz = sum(1 for r in scene.rooms if r.hazard is not None)
        if n_haz > 1:
            return ["requires n_hazards <= 1"]
        if not self._candidate_targets(scene):
            return ["requires candidate target room/lobby"]
        return []

    def build_question(self, scene: SceneSpec, rng: Any) -> Question:
        cands = self._candidate_targets(scene)
        # Prefer a room on the current optimal route so counterfactual often changes gold
        base_dists = exit_distances(scene, self.persona)
        finite = [(d, lbl) for lbl, d in base_dists.items() if math.isfinite(d)]
        target = cands[int(rng.integers(0, len(cands)))]
        if finite:
            best_lbl = min(finite)[1]
            dp = best_route(scene, self.persona, best_lbl)
            r_ids = set(route_rooms(scene, dp))
            on_route = [c for c in cands if c.id in r_ids]
            if on_route:
                target = on_route[int(rng.integers(0, len(on_route)))]

        return Question(
            skill_id=self.skill_id,
            persona=self.persona,
            question_text=render_question(self.skill_id, {"room": target.label}, rng),
            answer_type=self.answer_type,
            options=self.exit_options(scene, rng, include_no_exit=True),
        )

    def solve(self, scene: SceneSpec, question: Question) -> Gold:
        target = next(
            (r for r in self._candidate_targets(scene) if r.label in question.question_text),
            None,
        )
        unedited = self.solve_nearest_exit(scene, self.persona)
        if target is None:
            return unedited

        ov = Overrides(add_hazard={target.id})
        dists = exit_distances(scene, persona=self.persona, overrides=ov)
        finite = [(d, lbl) for lbl, d in dists.items() if math.isfinite(d)]
        if not finite:
            return Gold(
                answer=ANS_NO_EXIT,
                answer_aux={
                    "target_room_id": target.id,
                    "unedited_gold": unedited.answer,
                    "route_rooms": 0,
                },
                evidence=Evidence(elements=[target.id], min_visibility=1.0),
            )
        finite.sort(key=lambda x: (x[0], x[1]))
        best_d, best_lbl = finite[0]
        dp = best_route(scene, self.persona, best_lbl, overrides=ov)
        ev = self.evidence_for_route(scene, dp)
        if target.id not in ev:
            ev.append(target.id)
        return Gold(
            answer=f"Exit {best_lbl}",
            answer_aux={
                "target_room_id": target.id,
                "unedited_gold": unedited.answer,
                "optimal_length_m": round(best_d, 1),
                "route_rooms": len(ev),
                "all_distances": {
                    k: (round(v, 3) if math.isfinite(v) else None) for k, v in dists.items()
                },
            },
            evidence=Evidence(elements=ev, min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        return self.score_exit_choice(gold, pred, None, scene=scene, persona=self.persona)
