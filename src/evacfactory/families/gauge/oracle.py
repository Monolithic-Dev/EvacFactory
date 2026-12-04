"""Oracle 1 solver for GaugeScene questions."""

from __future__ import annotations

from evacfactory.core.schemas import Gold, Question
from evacfactory.families.gauge.questions import GAUGE_SKILL_MAP
from evacfactory.families.gauge.schemas import GaugeScene


def oracle1(scene: GaugeScene, question: Question) -> Gold:
    skill = GAUGE_SKILL_MAP.get(str(question.skill_id))
    if skill is None:
        raise KeyError(f"Unknown gauge skill_id: {question.skill_id}")
    return skill.solve(scene, question)
