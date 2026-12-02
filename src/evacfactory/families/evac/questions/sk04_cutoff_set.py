"""sk04_cutoff_set: Set of non-fire, non-lift rooms unable to reach any exit."""

from __future__ import annotations

from typing import Any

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
from evacfactory.families.evac.oracle.graph import rooms_cut_off
from evacfactory.families.evac.questions.base import BaseSkill, normalise_label
from evacfactory.families.evac.questions.paraphrase import render_question


class Sk04CutoffSet(BaseSkill):
    skill_id = SkillId.SK04_CUTOFF_SET
    answer_type = AnswerType.SET
    tier = 0
    ablation_supported = False
    persona = Persona.DEFAULT
    severity_rule = "cutoff_set"

    def build_question(self, scene: SceneSpec, rng: Any) -> Question:
        return Question(
            skill_id=self.skill_id,
            persona=self.persona,
            question_text=render_question(self.skill_id, {}, rng),
            answer_type=self.answer_type,
            options=None,
        )

    def solve(self, scene: SceneSpec, question: Question) -> Gold:
        cut_ids = sorted(rooms_cut_off(scene, persona=self.persona))
        labels = sorted(self.label(scene, rid) for rid in cut_ids)
        return Gold(
            answer=labels,
            answer_aux={"count": len(labels), "route_rooms": 0},
            evidence=Evidence(elements=cut_ids, min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        if not isinstance(pred, list):
            return False, 0.0, Severity.CRITICAL
        gold_set = {normalise_label(x) for x in gold.answer}
        pred_set = {normalise_label(x) for x in pred}
        if gold_set == pred_set:
            return True, 1.0, None
        if gold_set - pred_set:
            return False, 0.0, Severity.CRITICAL
        return False, 0.0, Severity.MAJOR
