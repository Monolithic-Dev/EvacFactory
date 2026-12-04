"""Step 4: Implement Skill classes for this family."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import Gold, Question, Severity


class TemplateSkill:
    skill_id: str = "tk01_example"

    def preconditions(self, scene: Any) -> list[str]:
        _ = scene
        return []

    def build_question(self, scene: Any, rng: Any) -> Question:
        _ = (scene, rng)
        raise NotImplementedError

    def solve(self, scene: Any, question: Question) -> Gold:
        _ = (scene, question)
        raise NotImplementedError

    def score(
        self, gold: Gold, pred: Any, scene: Any | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = (gold, pred, scene)
        return (False, 0.0, Severity.MINOR)
