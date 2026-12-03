"""Answer comparison between Oracle 1 and Oracle 2 (question-oracle-spec.md §6)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from evacfactory.core.constants import O2_NUM_TOL_ABS_M, O2_NUM_TOL_REL
from evacfactory.core.schemas import AnswerType, SkillId


@dataclass(frozen=True)
class CompareResult:
    agree: bool
    detail: dict[str, Any] = field(default_factory=dict)


def _norm(s: Any) -> str:
    return " ".join(str(s).strip().casefold().split())


def compare_answers(
    skill_id: SkillId,
    answer_type: AnswerType,
    a1: Any,
    a2: Any,
) -> CompareResult:
    """Compare Oracle 1 (`a1`) and Oracle 2 (`a2`) answers per agreement rules."""
    if answer_type in (AnswerType.CHOICE, AnswerType.YES_NO):
        ok = _norm(a1) == _norm(a2)
        return CompareResult(agree=ok, detail={"a1": a1, "a2": a2})

    if answer_type == AnswerType.SET:
        s1 = {_norm(x) for x in (a1 or [])}
        s2 = {_norm(x) for x in (a2 or [])}
        ok = s1 == s2
        return CompareResult(
            agree=ok,
            detail={"only_o1": sorted(s1 - s2), "only_o2": sorted(s2 - s1)},
        )

    if answer_type == AnswerType.NUMBER:
        try:
            f1, f2 = float(a1), float(a2)
        except (TypeError, ValueError):
            return CompareResult(agree=False, detail={"a1": a1, "a2": a2, "reason": "non_numeric"})
        tol = max(O2_NUM_TOL_ABS_M, O2_NUM_TOL_REL * abs(f1))
        diff = abs(f1 - f2)
        return CompareResult(agree=diff <= tol + 1e-9, detail={"diff": diff, "tol": tol})

    raise NotImplementedError(f"compare_answers not yet implemented for {skill_id} ({answer_type})")
