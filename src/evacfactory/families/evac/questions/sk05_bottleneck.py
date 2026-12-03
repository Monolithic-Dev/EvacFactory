"""sk05_bottleneck: Single open interior door whose blocking cuts off the most rooms."""

from __future__ import annotations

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
from evacfactory.families.evac.oracle.graph import Overrides, rooms_cut_off
from evacfactory.families.evac.questions.base import BaseSkill, normalise_label
from evacfactory.families.evac.questions.paraphrase import render_question


class Sk05Bottleneck(BaseSkill):
    skill_id = SkillId.SK05_BOTTLENECK
    answer_type = AnswerType.CHOICE
    tier = 1
    ablation_supported = False
    persona = Persona.DEFAULT
    severity_rule = "bottleneck"

    @staticmethod
    def _door_desc(scene: SceneSpec, d: Door) -> str:
        rm = {r.id: r.label for r in scene.rooms}
        la, lb = sorted([rm.get(d.a, d.a), rm.get(d.b, d.b)])
        return f"the door between {la} and {lb}"

    @staticmethod
    def _open_interior_doors(scene: SceneSpec) -> list[Door]:
        return [
            d
            for d in sorted(scene.doors, key=lambda x: x.id)
            if d.b != "OUT" and not d.blocked and d.kind != "opening"
        ]

    def preconditions(self, scene: SceneSpec) -> list[str]:
        doors = self._open_interior_doors(scene)
        if len(doors) < 4:
            return ["requires >= 4 open interior doors"]
        base_cut = rooms_cut_off(scene, self.persona)
        impacts = sorted(
            (
                len(rooms_cut_off(scene, self.persona, Overrides(toggle_blocked={d.id})) - base_cut)
                for d in doors
            ),
            reverse=True,
        )
        if len(impacts) < 2 or impacts[0] < impacts[1] + 1:
            return ["requires unique bottleneck maximiser with margin >= 1"]
        return []

    def build_question(self, scene: SceneSpec, rng: Any) -> Question:
        base_cut = rooms_cut_off(scene, self.persona)
        doors = self._open_interior_doors(scene)
        scored = sorted(
            doors,
            key=lambda d: (
                -len(
                    rooms_cut_off(scene, self.persona, Overrides(toggle_blocked={d.id})) - base_cut
                ),
                d.id,
            ),
        )
        # Take top 4 distinct descriptions + ANS_CBD
        descs: list[str] = []
        for d in scored:
            desc = self._door_desc(scene, d)
            if desc not in descs:
                descs.append(desc)
            if len(descs) == 4:
                break
        opts = descs + [ANS_CBD]
        perm = rng.permutation(len(opts))
        return Question(
            skill_id=self.skill_id,
            persona=self.persona,
            question_text=render_question(self.skill_id, {}, rng),
            answer_type=self.answer_type,
            options=[opts[int(i)] for i in perm],
        )

    def solve(self, scene: SceneSpec, question: Question) -> Gold:
        base_cut = rooms_cut_off(scene, self.persona)
        doors = self._open_interior_doors(scene)
        impacts = [
            (
                len(
                    rooms_cut_off(scene, self.persona, Overrides(toggle_blocked={d.id})) - base_cut
                ),
                d,
            )
            for d in doors
        ]
        impacts.sort(key=lambda x: (-x[0], x[1].id))
        best_n, best_d = impacts[0]
        return Gold(
            answer=self._door_desc(scene, best_d),
            answer_aux={"newly_cut_off": [n for n, _ in impacts], "best_door_id": best_d.id},
            evidence=Evidence(elements=[best_d.id, best_d.a, best_d.b], min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: SceneSpec | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = scene
        if not isinstance(pred, str):
            return False, 0.0, Severity.MAJOR
        ok = normalise_label(pred) == normalise_label(gold.answer)
        return (True, 1.0, None) if ok else (False, 0.0, Severity.MAJOR)
