"""Step 5: Implement Oracle 1 solver for all family skills."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import Gold, Question


def oracle1(scene: Any, question: Question) -> Gold:
    _ = (scene, question)
    raise NotImplementedError("Dispatch question.skill_id to its deterministic solver")
