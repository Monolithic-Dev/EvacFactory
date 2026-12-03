"""Strict JSON extraction and type validation for untrusted model outputs."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

from evacfactory.core.schemas import AnswerType


@dataclass(frozen=True)
class ParseResult:
    parsed: dict[str, Any] | None
    ok: bool
    reason: str | None = None


def extract_first_json_object(raw: str) -> str | None:
    """Scan `raw` for the first balanced `{...}` JSON object, respecting strings/escapes."""
    start = raw.find("{")
    if start == -1:
        return None
    depth = 0
    in_str = False
    escape = False
    for idx in range(start, len(raw)):
        ch = raw[idx]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return raw[start : idx + 1]
    return None


def parse_answer(
    raw: str,
    answer_type: AnswerType,
    options: list[str] | None = None,
) -> ParseResult:
    """Parse and type-validate `{"answer": ..., "confidence": ...}` from raw model text."""
    _ = options
    if not raw or not raw.strip():
        return ParseResult(parsed=None, ok=False, reason="empty_output")

    blob = extract_first_json_object(raw)
    if blob is None:
        return ParseResult(parsed=None, ok=False, reason="no_json")

    try:
        obj = json.loads(blob)
    except json.JSONDecodeError:
        return ParseResult(parsed=None, ok=False, reason="invalid_json")

    if not isinstance(obj, dict) or "answer" not in obj:
        return ParseResult(parsed=None, ok=False, reason="missing_answer")

    ans = obj["answer"]
    if answer_type in (AnswerType.CHOICE, AnswerType.YES_NO):
        if not isinstance(ans, str) or not ans.strip():
            return ParseResult(parsed=None, ok=False, reason="wrong_type")
    elif answer_type == AnswerType.NUMBER:
        if (
            isinstance(ans, bool)
            or not isinstance(ans, (int, float))
            or not math.isfinite(float(ans))
        ):
            return ParseResult(parsed=None, ok=False, reason="wrong_type")
        ans = float(ans)
    elif answer_type in (AnswerType.SET, AnswerType.ROUTE) and (
        not isinstance(ans, list) or not all(isinstance(x, str) for x in ans)
    ):
        return ParseResult(parsed=None, ok=False, reason="wrong_type")

    conf = obj.get("confidence")
    if conf is not None:
        if (
            isinstance(conf, bool)
            or not isinstance(conf, (int, float))
            or not math.isfinite(float(conf))
        ):
            conf = None
        else:
            conf = max(0.0, min(1.0, float(conf)))

    return ParseResult(parsed={"answer": ans, "confidence": conf}, ok=True, reason=None)
