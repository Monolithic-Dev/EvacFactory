"""sk02_nearest_exit: Shortest walking exit from 'You are here' (default persona)."""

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


class Sk02NearestExit(BaseSkill):
    skill_id = SkillId.SK02_NEAREST_EXIT
    answer_type = AnswerType.CHOICE
    tier = 0
    ablation_supported = True
    persona = Persona.DEFAULT
    severity_rule = "exit_choice"

    def preconditions(self, scene: SceneSpec) -> list[str]:
        reasons: list[str] = []
        if any(r.hazard is not None for r in scene.rooms):
            reasons.append("requires n_hazards == 0")
        exits = [d for d in scene.doors if d.b == "OUT"]
        if len(exits) < 2:
            reasons.append("requires >= 2 exits")
        return reasons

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
