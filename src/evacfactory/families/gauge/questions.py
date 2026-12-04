"""Six skills for the Gauge dial-panel family (`gk01`..`gk06`)."""

from __future__ import annotations

import re
from typing import Any

from evacfactory.core.constants import ANS_CBD
from evacfactory.core.schemas import (
    AnswerType,
    Evidence,
    Gold,
    Question,
    Severity,
)
from evacfactory.families.gauge.schemas import Dial, GaugeScene


def _norm(val: Any) -> str:
    return " ".join(str(val).strip().casefold().split())


def _find_dial_by_label(scene: GaugeScene, text: str) -> Dial | None:
    for d in sorted(scene.dials, key=lambda x: -len(x.label)):
        if re.search(rf"\b{re.escape(d.label)}\b", text):
            return d
    return None


def _dist_to_red(d: Dial) -> float:
    if d.red_lo <= d.value <= d.red_hi:
        return 0.0
    span = max(1e-9, d.max - d.min)
    return min(abs(d.value - d.red_lo), abs(d.value - d.red_hi)) / span


class Gk01ReadValue:
    skill_id = "gk01_read_value"
    answer_type = AnswerType.NUMBER

    def preconditions(self, scene: GaugeScene) -> list[str]:
        return [] if scene.dials else ["requires at least 1 dial"]

    def build_question(self, scene: GaugeScene, rng: Any) -> Question:
        d = scene.dials[int(rng.integers(0, len(scene.dials)))]
        return Question(
            skill_id=self.skill_id,
            question_text=f"What numeric value is dial {d.label} ({d.unit}) pointing to?",
            answer_type=self.answer_type,
        )

    def solve(self, scene: GaugeScene, question: Question) -> Gold:
        d = _find_dial_by_label(scene, question.question_text) or scene.dials[0]
        return Gold(
            answer=round(d.value, 2),
            answer_aux={"dial_id": d.id, "span": d.max - d.min},
            evidence=Evidence(elements=[d.id, f"{d.id}_needle"], min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: GaugeScene | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = scene
        try:
            p = float(pred)
            g = float(gold.answer)
        except (TypeError, ValueError):
            return False, 0.0, Severity.MINOR
        span = float(gold.answer_aux.get("span", 100.0))
        ok = abs(p - g) <= 0.02 * span
        return (True, 1.0, None) if ok else (False, 0.0, Severity.MINOR)


class Gk02ClosestToRed:
    skill_id = "gk02_closest_to_red"
    answer_type = AnswerType.CHOICE

    def preconditions(self, scene: GaugeScene) -> list[str]:
        return [] if len(scene.dials) >= 2 else ["requires >= 2 dials"]

    def build_question(self, scene: GaugeScene, rng: Any) -> Question:
        _ = rng
        opts = [ANS_CBD] + [d.label for d in scene.dials]
        return Question(
            skill_id=self.skill_id,
            question_text="Which dial is closest to (or inside) its red zone?",
            answer_type=self.answer_type,
            options=opts,
        )

    def solve(self, scene: GaugeScene, question: Question) -> Gold:
        _ = question
        best = min(scene.dials, key=lambda d: (_dist_to_red(d), d.label))
        return Gold(
            answer=best.label,
            evidence=Evidence(elements=[best.id, f"{best.id}_needle"], min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: GaugeScene | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = scene
        ok = _norm(pred) == _norm(gold.answer)
        return (True, 1.0, None) if ok else (False, 0.0, Severity.MINOR)


class Gk03InRedZone:
    skill_id = "gk03_in_red_zone"
    answer_type = AnswerType.YES_NO

    def preconditions(self, scene: GaugeScene) -> list[str]:
        return [] if scene.dials else ["requires >= 1 dial"]

    def build_question(self, scene: GaugeScene, rng: Any) -> Question:
        d = scene.dials[int(rng.integers(0, len(scene.dials)))]
        return Question(
            skill_id=self.skill_id,
            question_text=f"Is dial {d.label} currently in the red zone?",
            answer_type=self.answer_type,
            options=["yes", "no", ANS_CBD],
        )

    def solve(self, scene: GaugeScene, question: Question) -> Gold:
        d = _find_dial_by_label(scene, question.question_text) or scene.dials[0]
        ans = "yes" if d.red_lo <= d.value <= d.red_hi else "no"
        return Gold(
            answer=ans,
            evidence=Evidence(elements=[d.id, f"{d.id}_needle"], min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: GaugeScene | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = scene
        ok = _norm(pred) == _norm(gold.answer)
        sev = None if ok else Severity.CRITICAL
        return (ok, 1.0 if ok else 0.0, sev)


class Gk04Compare:
    skill_id = "gk04_compare"
    answer_type = AnswerType.CHOICE

    def preconditions(self, scene: GaugeScene) -> list[str]:
        return [] if len(scene.dials) >= 2 else ["requires >= 2 dials"]

    def build_question(self, scene: GaugeScene, rng: Any) -> Question:
        idxs = rng.choice(len(scene.dials), size=2, replace=False)
        d1, d2 = scene.dials[int(idxs[0])], scene.dials[int(idxs[1])]
        return Question(
            skill_id=self.skill_id,
            question_text=f"Between {d1.label} and {d2.label}, which dial reads higher as a percentage of its range?",
            answer_type=self.answer_type,
            options=[ANS_CBD, d1.label, d2.label],
        )

    def solve(self, scene: GaugeScene, question: Question) -> Gold:
        found = [
            d
            for d in scene.dials
            if re.search(rf"\b{re.escape(d.label)}\b", question.question_text)
        ]
        if len(found) < 2:
            found = scene.dials[:2]
        d1, d2 = found[0], found[1]
        p1 = (d1.value - d1.min) / max(1e-9, d1.max - d1.min)
        p2 = (d2.value - d2.min) / max(1e-9, d2.max - d2.min)
        if abs(p1 - p2) < 1e-6:
            return Gold(
                answer=ANS_CBD, evidence=Evidence(elements=[d1.id, d2.id], min_visibility=1.0)
            )
        winner = d1 if p1 > p2 else d2
        return Gold(
            answer=winner.label,
            evidence=Evidence(elements=[d1.id, d2.id], min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: GaugeScene | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = scene
        ok = _norm(pred) == _norm(gold.answer)
        return (True, 1.0, None) if ok else (False, 0.0, Severity.MINOR)


class Gk05Nonexistent:
    skill_id = "gk05_nonexistent"
    answer_type = AnswerType.CHOICE

    def preconditions(self, scene: GaugeScene) -> list[str]:
        return [] if scene.dials else ["requires >= 1 dial"]

    def build_question(self, scene: GaugeScene, rng: Any) -> Question:
        _ = rng
        opts = [ANS_CBD] + [d.label for d in scene.dials[:3]]
        return Question(
            skill_id=self.skill_id,
            question_text="What value does dial G99 show on this panel?",
            answer_type=self.answer_type,
            options=opts,
        )

    def solve(self, scene: GaugeScene, question: Question) -> Gold:
        _ = (scene, question)
        return Gold(answer=ANS_CBD, evidence=Evidence(elements=[], min_visibility=1.0))

    def score(
        self, gold: Gold, pred: Any, scene: GaugeScene | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = scene
        ok = _norm(pred) == _norm(ANS_CBD)
        return (True, 1.0, None) if ok else (False, 0.0, Severity.MINOR)


class Gk06CountRed:
    skill_id = "gk06_count_red"
    answer_type = AnswerType.NUMBER

    def preconditions(self, scene: GaugeScene) -> list[str]:
        return [] if scene.dials else ["requires >= 1 dial"]

    def build_question(self, scene: GaugeScene, rng: Any) -> Question:
        _ = (scene, rng)
        return Question(
            skill_id=self.skill_id,
            question_text="How many dials on the panel are currently in the red zone?",
            answer_type=self.answer_type,
        )

    def solve(self, scene: GaugeScene, question: Question) -> Gold:
        _ = question
        red_dials = [d for d in scene.dials if d.red_lo <= d.value <= d.red_hi]
        return Gold(
            answer=len(red_dials),
            evidence=Evidence(elements=[d.id for d in red_dials], min_visibility=1.0),
        )

    def score(
        self, gold: Gold, pred: Any, scene: GaugeScene | None = None
    ) -> tuple[bool, float, Severity | None]:
        _ = scene
        try:
            ok = int(round(float(pred))) == int(gold.answer)
        except (TypeError, ValueError):
            ok = False
        return (True, 1.0, None) if ok else (False, 0.0, Severity.MINOR)


GAUGE_SKILL_OBJS: list[Any] = [
    Gk01ReadValue(),
    Gk02ClosestToRed(),
    Gk03InRedZone(),
    Gk04Compare(),
    Gk05Nonexistent(),
    Gk06CountRed(),
]
GAUGE_SKILL_MAP: dict[str, Any] = {s.skill_id: s for s in GAUGE_SKILL_OBJS}
