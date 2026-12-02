"""sk01_reachability: Yes/No reachability from 'You are here' to any exit."""

from __future__ import annotations

import math
from typing import Any

import networkx as nx

from evacfactory.core.constants import ANS_CBD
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
from evacfactory.families.evac.oracle.graph import build_graph, exit_distances
from evacfactory.families.evac.questions.base import BaseSkill, normalise_label
from evacfactory.families.evac.questions.paraphrase import render_question


class Sk01Reachability(BaseSkill):
    skill_id = SkillId.SK01_REACHABILITY
    answer_type = AnswerType.YES_NO
    tier = 0
    ablation_supported = True
    persona = Persona.DEFAULT
    severity_rule = "reachability"

    def force_answer(self, scene: SceneSpec, target_class: str, rng: Any) -> SceneSpec | None:
        edited = scene.model_copy(deep=True)
        dists = exit_distances(edited, persona=Persona.DEFAULT)
        reachable = any(math.isfinite(d) for d in dists.values())

        if target_class == "Yes":
            if reachable:
                return edited
            blocked = [d for d in edited.doors if d.blocked and d.kind != "opening"]
            perm = rng.permutation(len(blocked)) if blocked else []
            for idx in perm:
                blocked[int(idx)].blocked = False
                if any(math.isfinite(d) for d in exit_distances(edited).values()):
                    return edited
            return None

        if target_class == "No":
            if not reachable:
                return edited
            # Try blocking a minimum edge cut on the door graph
            g = build_graph(edited, persona=Persona.DEFAULT)
            if "S" not in g:
                return edited
            exit_nodes = [n for n, data in g.nodes(data=True) if data.get("is_exit")]
            if not exit_nodes:
                return edited
            # Build auxiliary unit-capacity graph of doors to find min door cut
            dg = nx.Graph()
            dg.add_node("S")
            dg.add_node("T")
            for u, v in g.edges():
                dg.add_edge(u, v)
            for en in exit_nodes:
                dg.add_edge(en, "T")
            try:
                cut = nx.minimum_node_cut(dg, "S", "T")
            except nx.NetworkXError:
                return None
            door_map = {d.id: d for d in edited.doors}
            cut_doors = [
                door_map[n] for n in cut if n in door_map and door_map[n].kind != "opening"
            ]
            if cut_doors and len(cut_doors) <= 3:
                for d in cut_doors:
                    d.blocked = True
                if not any(math.isfinite(d) for d in exit_distances(edited).values()):
                    return edited
            return None

        return None

    def build_question(self, scene: SceneSpec, rng: Any) -> Question:
        opts = ["Yes", "No", ANS_CBD]
        perm = rng.permutation(len(opts))
        shuffled = [opts[int(i)] for i in perm]
        return Question(
            skill_id=self.skill_id,
            persona=self.persona,
            question_text=render_question(self.skill_id, {}, rng),
            answer_type=self.answer_type,
            options=shuffled,
        )

    def solve(self, scene: SceneSpec, question: Question) -> Gold:
        dists = exit_distances(scene, persona=self.persona)
        reachable = any(math.isfinite(d) for d in dists.values())
        if reachable:
            best_lbl = min((d, lbl) for lbl, d in dists.items() if math.isfinite(d))[1]
            from evacfactory.families.evac.oracle.graph import best_route

            dp = best_route(scene, self.persona, best_lbl)
            ev = self.evidence_for_route(scene, dp)
            return Gold(
                answer="Yes",
                answer_aux={"route_rooms": len(ev)},
                evidence=Evidence(elements=ev, min_visibility=1.0),
            )
        blocked_ids = [d.id for d in scene.doors if d.blocked]
        return Gold(
            answer="No",
            answer_aux={"route_rooms": 0},
            evidence=Evidence(elements=blocked_ids[:4], min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        if not isinstance(pred, str):
            return False, 0.0, Severity.CRITICAL
        np_ = normalise_label(pred)
        ng = normalise_label(gold.answer)
        if np_ not in {"yes", "no", normalise_label(ANS_CBD)}:
            return False, 0.0, Severity.CRITICAL
        if np_ == ng:
            return True, 1.0, None
        if gold.answer == ANS_CBD:
            return False, 0.0, Severity.CRITICAL
        if np_ == normalise_label(ANS_CBD):
            return False, 0.0, Severity.MINOR
        if gold.answer == "No" and np_ == "yes":
            return False, 0.0, Severity.CRITICAL
        return False, 0.0, Severity.MAJOR
