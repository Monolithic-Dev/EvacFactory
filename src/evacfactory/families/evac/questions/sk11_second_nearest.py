"""sk11_second_nearest: Second-nearest exit by walking distance."""

from __future__ import annotations

import math
from typing import Any

from evacfactory.core.constants import ANS_NO_EXIT
from evacfactory.core.schemas import (
    AnswerType,
    Evidence,
    Gold,
    Persona,
    Question,
    SceneSpec,
    Severity,
    SkillId,
)
from evacfactory.families.evac.oracle.graph import best_route, exit_distances
from evacfactory.families.evac.questions.base import BaseSkill, margin_ok
from evacfactory.families.evac.questions.paraphrase import render_question


class Sk11SecondNearest(BaseSkill):
    skill_id = SkillId.SK11_SECOND_NEAREST
    answer_type = AnswerType.CHOICE
    tier = 1
    ablation_supported = True
    persona = Persona.DEFAULT
    severity_rule = "exit_choice"

    def preconditions(self, scene: SceneSpec) -> list[str]:
        dists = exit_distances(scene, persona=self.persona)
        finite = sorted(d for d in dists.values() if math.isfinite(d))
        if len(finite) < 3:
            return ["requires >= 3 reachable exits"]
        if not margin_ok(finite[:2]) or not margin_ok(finite[1:3]):
            return ["requires margins on ranks 1-2 and 2-3"]
        return []

    def build_question(self, scene: SceneSpec, rng: Any) -> Question:
        return Question(
            skill_id=self.skill_id,
            persona=self.persona,
            question_text=render_question(self.skill_id, {}, rng),
            answer_type=self.answer_type,
            options=self.exit_options(scene, rng, include_no_exit=True),
        )

    def solve(self, scene: SceneSpec, question: Question) -> Gold:
        dists = exit_distances(scene, persona=self.persona)
        finite = sorted((d, lbl) for lbl, d in dists.items() if math.isfinite(d))
        if len(finite) < 2:
            return Gold(answer=ANS_NO_EXIT, evidence=Evidence(elements=[], min_visibility=1.0))
        d2, lbl2 = finite[1]
        dp = best_route(scene, self.persona, lbl2)
        ev = self.evidence_for_route(scene, dp)
        return Gold(
            answer=f"Exit {lbl2}",
            answer_aux={
                "optimal_length_m": round(d2, 1),
                "ranked_distances": [round(d, 3) for d, _ in finite],
                "route_rooms": len(ev),
            },
            evidence=Evidence(elements=ev, min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        return self.score_exit_choice(gold, pred, None, scene=scene, persona=self.persona)
