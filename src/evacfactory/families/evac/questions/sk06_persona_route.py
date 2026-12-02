"""sk06_persona_route: Wheelchair-accessible shortest exit."""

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


class Sk06PersonaRoute(BaseSkill):
    skill_id = SkillId.SK06_PERSONA_ROUTE
    answer_type = AnswerType.CHOICE
    tier = 0
    ablation_supported = True
    persona = Persona.WHEELCHAIR
    severity_rule = "exit_choice"

    def preconditions(self, scene: SceneSpec) -> list[str]:
        exits = [d for d in scene.doors if d.b == "OUT"]
        if not any(d.step_free for d in exits):
            return ["requires >= 1 step_free exit"]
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
        wc_gold = self.solve_nearest_exit(scene, Persona.WHEELCHAIR)
        def_gold = self.solve_nearest_exit(scene, Persona.DEFAULT)
        wc_gold.answer_aux["default_gold"] = def_gold.answer
        wc_gold.answer_aux["persona_sensitive"] = wc_gold.answer != def_gold.answer
        return wc_gold

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        return self.score_exit_choice(gold, pred, None, scene=scene, persona=self.persona)
