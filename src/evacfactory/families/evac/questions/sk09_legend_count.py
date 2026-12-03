"""sk09_legend_count: Exact count of fire extinguisher markers."""

from __future__ import annotations

from typing import Any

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
from evacfactory.families.evac.questions.base import BaseSkill
from evacfactory.families.evac.questions.paraphrase import render_question


class Sk09LegendCount(BaseSkill):
    skill_id = SkillId.SK09_LEGEND_COUNT
    answer_type = AnswerType.NUMBER
    tier = 1
    ablation_supported = False
    persona = Persona.DEFAULT
    severity_rule = "minor_only"

    def preconditions(self, scene: SceneSpec) -> list[str]:
        if "extinguisher" not in scene.legend_items and scene.knobs.n_extinguishers == 0:
            return ["requires extinguisher legend or n_extinguishers > 0"]
        return []

    def build_question(self, scene: SceneSpec, rng: Any) -> Question:
        return Question(
            skill_id=self.skill_id,
            persona=self.persona,
            question_text=render_question(self.skill_id, {}, rng),
            answer_type=self.answer_type,
            options=None,
        )

    def solve(self, scene: SceneSpec, question: Question) -> Gold:
        exts = [m for m in scene.markers if m.kind == MarkerKind.EXTINGUISHER]
        return Gold(
            answer=float(len(exts)),
            answer_aux={"count": len(exts), "route_rooms": 0},
            evidence=Evidence(elements=[m.id for m in exts], min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = scene
        if isinstance(pred, bool) or not isinstance(pred, (int, float)):
            return False, 0.0, Severity.MINOR
        ok = abs(float(pred) - float(gold.answer)) < 1e-6
        return (True, 1.0, None) if ok else (False, 0.0, Severity.MINOR)
