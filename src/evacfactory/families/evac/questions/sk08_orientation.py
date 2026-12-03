"""sk08_orientation: Compass orientation of perimeter exits using north_deg."""

from __future__ import annotations

import re
from typing import Any

from evacfactory.core.constants import ANS_CBD
from evacfactory.core.schemas import (
    AnswerType,
    Door,
    Evidence,
    Gold,
    Persona,
    Question,
    SceneSpec,
    Severity,
    SkillId,
)
from evacfactory.families.evac.questions.base import BaseSkill, normalise_label
from evacfactory.families.evac.questions.paraphrase import render_question

COMPASS_ANGLES = {"north": 0, "east": 90, "south": 180, "west": 270}


def _exit_side_angle(d: Door, w: int, h: int) -> int:
    # Image angle: 0=top (y=0), 90=right (x=w), 180=bottom (y=h), 270=left (x=0)
    if d.wall.orient == "h":
        return 0 if d.wall.line == 0 else 180
    return 270 if d.wall.line == 0 else 90


class Sk08Orientation(BaseSkill):
    skill_id = SkillId.SK08_ORIENTATION
    answer_type = AnswerType.CHOICE
    tier = 1
    ablation_supported = False
    persona = Persona.DEFAULT
    severity_rule = "minor_only"

    @staticmethod
    def _exits_by_compass(scene: SceneSpec) -> dict[str, list[Door]]:
        out: dict[str, list[Door]] = {c: [] for c in COMPASS_ANGLES}
        exits = [d for d in scene.doors if d.b == "OUT" and d.exit_label]
        for d in exits:
            side_ang = _exit_side_angle(d, scene.grid.width, scene.grid.height)
            for cname, cang in COMPASS_ANGLES.items():
                if (scene.north_deg + cang) % 360 == side_ang:
                    out[cname].append(d)
        return out

    def preconditions(self, scene: SceneSpec) -> list[str]:
        by_c = self._exits_by_compass(scene)
        sides_present = sum(1 for v in by_c.values() if v)
        unique_sides = [c for c, v in by_c.items() if len(v) == 1]
        if sides_present < 3 or not unique_sides:
            return ["requires >= 3 distinct sides with exits and >= 1 unique side"]
        return []

    def build_question(self, scene: SceneSpec, rng: Any) -> Question:
        by_c = self._exits_by_compass(scene)
        unique_sides = sorted(c for c, v in by_c.items() if len(v) == 1)
        asked = unique_sides[int(rng.integers(0, len(unique_sides)))]
        return Question(
            skill_id=self.skill_id,
            persona=self.persona,
            question_text=render_question(self.skill_id, {"direction": asked}, rng),
            answer_type=self.answer_type,
            options=self.exit_options(scene, rng, include_no_exit=False),
        )

    def solve(self, scene: SceneSpec, question: Question) -> Gold:
        by_c = self._exits_by_compass(scene)
        cleaned = question.question_text.casefold().replace("north arrow", "")
        m = re.search(r"\b(north|east|south|west)\b", cleaned)
        asked = m.group(1) if m else "north"
        matches = by_c.get(asked, [])
        if len(matches) != 1:
            return Gold(answer=ANS_CBD, evidence=Evidence(elements=[], min_visibility=1.0))
        ex = matches[0]
        return Gold(
            answer=f"Exit {ex.exit_label}",
            answer_aux={"direction": asked, "north_deg": scene.north_deg},
            evidence=Evidence(elements=[ex.id], min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = scene
        if not isinstance(pred, str):
            return False, 0.0, Severity.MINOR
        ok = normalise_label(pred) == normalise_label(gold.answer)
        return (True, 1.0, None) if ok else (False, 0.0, Severity.MINOR)
