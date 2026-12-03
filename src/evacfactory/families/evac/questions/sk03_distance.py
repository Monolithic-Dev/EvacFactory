"""sk03_distance: Shortest usable walking distance in metres to Exit X."""

from __future__ import annotations

import math
from typing import Any

from evacfactory.core.constants import NUM_TOL_ABS_M, NUM_TOL_REL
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
from evacfactory.families.evac.oracle.graph import best_route, exit_distances
from evacfactory.families.evac.questions.base import BaseSkill
from evacfactory.families.evac.questions.paraphrase import render_question


class Sk03Distance(BaseSkill):
    skill_id = SkillId.SK03_DISTANCE
    answer_type = AnswerType.NUMBER
    tier = 1
    ablation_supported = False
    persona = Persona.DEFAULT
    severity_rule = "distance"

    def preconditions(self, scene: SceneSpec) -> list[str]:
        reasons: list[str] = []
        if not scene.knobs.scale_bar:
            reasons.append("requires scale_bar")
        dists = exit_distances(scene, persona=self.persona)
        if not any(math.isfinite(d) for d in dists.values()):
            reasons.append("requires >= 1 reachable exit")
        return reasons

    def build_question(self, scene: SceneSpec, rng: Any) -> Question:
        dists = exit_distances(scene, persona=self.persona)
        reachable = sorted(lbl for lbl, d in dists.items() if math.isfinite(d))
        chosen = reachable[int(rng.integers(0, len(reachable)))]
        return Question(
            skill_id=self.skill_id,
            persona=self.persona,
            question_text=render_question(self.skill_id, {"exit": chosen}, rng),
            answer_type=self.answer_type,
            options=None,
        )

    @staticmethod
    def _extract_exit(question_text: str) -> str:
        for tok in question_text.replace("?", "").replace(".", "").split():
            if len(tok) == 1 and tok in "ABCDE":
                return tok
        return "A"

    def solve(self, scene: SceneSpec, question: Question) -> Gold:
        ex = self._extract_exit(question.question_text)
        dists = exit_distances(scene, persona=self.persona)
        d_m = dists.get(ex, math.inf)
        dp = best_route(scene, self.persona, ex) if math.isfinite(d_m) else []
        ev = self.evidence_for_route(scene, dp)
        val = round(d_m, 1) if math.isfinite(d_m) else 0.0
        return Gold(
            answer=val,
            answer_aux={
                "exit": ex,
                "tolerance_abs_m": NUM_TOL_ABS_M,
                "tolerance_rel": NUM_TOL_REL,
                "route_rooms": len(ev),
            },
            evidence=Evidence(elements=ev, min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = scene
        if isinstance(pred, bool) or not isinstance(pred, (int, float)):
            return False, 0.0, Severity.MAJOR
        g = float(gold.answer)
        a = float(pred)
        if not math.isfinite(a):
            return False, 0.0, Severity.MAJOR
        tol = max(NUM_TOL_ABS_M, NUM_TOL_REL * abs(g))
        err = abs(a - g)
        if err <= tol + 1e-9:
            return True, 1.0, None
        if err > 0.25 * max(g, 1e-6):
            return False, 0.0, Severity.MAJOR
        return False, 0.0, Severity.MINOR
