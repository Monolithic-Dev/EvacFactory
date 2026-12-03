"""sk12_route_verify: Ordered room-label route from 'You are here' to Exit X."""

from __future__ import annotations

import math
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
from evacfactory.families.evac.oracle.graph import best_route, exit_distances, route_rooms
from evacfactory.families.evac.oracle.verifier import verify_route
from evacfactory.families.evac.questions.base import BaseSkill
from evacfactory.families.evac.questions.paraphrase import render_question


class Sk12RouteVerify(BaseSkill):
    skill_id = SkillId.SK12_ROUTE_VERIFY
    answer_type = AnswerType.ROUTE
    tier = 1
    ablation_supported = False
    persona = Persona.DEFAULT
    severity_rule = "route"

    def preconditions(self, scene: SceneSpec) -> list[str]:
        dists = exit_distances(scene, persona=self.persona)
        for lbl, d in sorted(dists.items()):
            if math.isfinite(d):
                dp = best_route(scene, self.persona, lbl)
                if len(route_rooms(scene, dp)) >= 3:
                    return []
        return ["requires gold route >= 3 rooms"]

    def build_question(self, scene: SceneSpec, rng: Any) -> Question:
        dists = exit_distances(scene, persona=self.persona)
        valid_exits = [
            lbl
            for lbl, d in sorted(dists.items())
            if math.isfinite(d)
            and len(route_rooms(scene, best_route(scene, self.persona, lbl))) >= 3
        ]
        chosen = valid_exits[int(rng.integers(0, len(valid_exits)))]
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
        dp = best_route(scene, self.persona, ex)
        r_ids = route_rooms(scene, dp)
        route_gold = [self.label(scene, rid) for rid in r_ids] + [f"Exit {ex}"]
        opt_m = round(dists.get(ex, 0.0), 1)
        return Gold(
            answer=route_gold,
            answer_aux={
                "exit": ex,
                "route_gold": route_gold,
                "optimal_length_m": opt_m,
                "route_rooms": len(r_ids),
            },
            evidence=Evidence(elements=self.evidence_for_route(scene, dp), min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        if not isinstance(pred, list) or not all(isinstance(x, str) for x in pred):
            return False, 0.0, Severity.CRITICAL
        if scene is None:
            ok = [x.strip().casefold() for x in pred] == [x.strip().casefold() for x in gold.answer]
            return (True, 1.0, None) if ok else (False, 0.0, Severity.MAJOR)
        ex = str(gold.answer_aux.get("exit", "A"))
        verdict = verify_route(scene, self.persona, ex, pred)
        if not verdict.valid:
            return False, 0.0, Severity.CRITICAL
        if verdict.optimal:
            return True, 1.0, None
        opt_m = float(gold.answer_aux.get("optimal_length_m") or 1.0)
        if verdict.length_m >= 1.25 * opt_m:
            return False, 0.5, Severity.MAJOR
        return False, 0.0, Severity.MINOR
