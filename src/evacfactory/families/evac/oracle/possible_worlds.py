"""Possible-worlds enumeration for ablation variants (implemented in Phase 7)."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import Question, SceneSpec
from evacfactory.families.evac.oracle.graph import Overrides


def worlds_for(scene: SceneSpec, element_id: str) -> list[Overrides]:
    """Return possible-world Overrides for `element_id` (Phase 7)."""
    raise NotImplementedError("Possible worlds are implemented in Phase 7")


def answers_across_states(
    skill: Any,
    scene: SceneSpec,
    question: Question,
    element_id: str,
) -> set[Any]:
    """Evaluate `skill` across all possible worlds for `element_id` (Phase 7)."""
    raise NotImplementedError("Possible worlds are implemented in Phase 7")
