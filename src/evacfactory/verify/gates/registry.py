"""Ordered gate registry and runners (ITEM_GATES, BUILD_GATES)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import GateResult, Item
from evacfactory.verify.gates.g01_schema import GATE as G01
from evacfactory.verify.gates.g02_precondition import GATE as G02
from evacfactory.verify.gates.g03_margin import GATE as G03
from evacfactory.verify.gates.g04_visibility import GATE as G04
from evacfactory.verify.gates.g05_ocr import GATE as G05
from evacfactory.verify.gates.g06_oracle_agree import GATE as G06
from evacfactory.verify.gates.g07_min_stroke import GATE as G07
from evacfactory.verify.gates.g08_balance import GATE as G08
from evacfactory.verify.gates.g09_dedup import GATE as G09
from evacfactory.verify.gates.g10_lexical_leak import GATE as G10
from evacfactory.verify.gates.g11_twin_validity import GATE as G11
from evacfactory.verify.gates.g12_determinism import GATE as G12

ITEM_GATES: list[Gate] = [G01, G02, G03, G04, G05, G06, G07, G11]
BUILD_GATES: list[Gate] = [G08, G09, G10, G12]


class NotApplicable(Exception):
    """Raised by a gate when it does not apply to a given family."""


REASON_CODES: dict[str, str] = {
    "G01_schema": "SCHEMA_FAIL",
    "G02_precondition": "PRECOND_FAIL",
    "G03_margin": "MARGIN_FAIL",
    "G04_visibility": "VIS_FAIL",
    "G05_ocr": "OCR_FAIL",
    "G06_oracle_agree": "O2_DISAGREE",
    "G07_min_stroke": "STROKE_FAIL",
    "G08_balance": "BALANCE_FAIL",
    "G09_dedup": "DUP_STRUCT",
    "G10_lexical_leak": "LEXICAL_LEAK",
    "G11_twin_validity": "TWIN_FAIL",
    "G12_determinism": "NONDETERMINISM",
}


def run_item_gates(
    ctx: GateContext,
    *,
    stop_on_fail: bool = True,
    allowed_gates: tuple[str, ...] | set[str] | None = None,
) -> dict[str, GateResult]:
    """Run ITEM_GATES in fixed order, skipping unsupported gates and catching exceptions."""
    results: dict[str, GateResult] = {}
    for gate in ITEM_GATES:
        if allowed_gates is not None and gate.gate_id not in allowed_gates:
            continue
        try:
            res = gate.check(ctx)
        except NotApplicable:
            res = GateResult(gate=gate.gate_id, passed=True, reason_code="NOT_APPLICABLE")
        except Exception as exc:
            res = GateResult(
                gate=gate.gate_id,
                passed=False,
                reason_code="GATE_ERROR",
                detail={"exception": str(exc)},
            )
        results[gate.gate_id] = res
        if not res.passed and stop_on_fail:
            break
    return results


def run_build_gates(
    items: list[Item],
    scenes: dict[str, Any],
    build_dir: Path | None = None,
    *,
    allowed_gates: tuple[str, ...] | set[str] | None = None,
) -> dict[str, GateResult]:
    """Run BUILD_GATES over accepted items and scenes."""
    ctx = GateContext(
        accepted_items=items,
        accepted_scenes=scenes,
        build_dir=build_dir,
    )
    results: dict[str, GateResult] = {}
    for gate in BUILD_GATES:
        if allowed_gates is not None and gate.gate_id not in allowed_gates:
            continue
        try:
            res = gate.check(ctx)
        except NotApplicable:
            res = GateResult(gate=gate.gate_id, passed=True, reason_code="NOT_APPLICABLE")
        except Exception as exc:
            res = GateResult(
                gate=gate.gate_id,
                passed=False,
                reason_code="GATE_ERROR",
                detail={"exception": str(exc)},
            )
        results[gate.gate_id] = res
    return results
