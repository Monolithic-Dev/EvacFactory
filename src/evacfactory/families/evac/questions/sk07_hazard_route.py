"""sk07_hazard_route: Shortest exit avoiding fire hazards."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import (
    AnswerType,
    Gold,
    Persona,
    Question,
    SceneSpec,
    Severity,
    SkillId,
)
from evacfactory.families.evac.questions.base import BaseSkill
from evacfactory.families.evac.questions.paraphrase import render_question


class Sk07HazardRoute(BaseSkill):
    skill_id = SkillId.SK07_HAZARD_ROUTE
    answer_type = AnswerType.CHOICE
    tier = 0
    ablation_supported = True
    persona = Persona.DEFAULT
    severity_rule = "exit_choice"

    def preconditions(self, scene: SceneSpec) -> list[str]:
        if not any(r.hazard is not None for r in scene.rooms):
            return ["requires n_hazards >= 1"]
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
        return self.solve_nearest_exit(scene, self.persona)

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        return self.score_exit_choice(gold, pred, None, scene=scene, persona=self.persona)
