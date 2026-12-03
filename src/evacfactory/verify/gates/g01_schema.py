"""G01_schema: Pydantic + SceneSpec invariant validation."""

from __future__ import annotations

from typing import Literal

from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import GateResult


class G01Schema(Gate):
    gate_id: str = "G01_schema"
    level: Literal["scene", "item", "build"] = "scene"

    def check(self, ctx: GateContext) -> GateResult:
        if ctx.scene is None:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="SCHEMA_FAIL",
                detail={"error": "missing scene"},
            )
        violations = ctx.scene.invariant_violations()
        if violations:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                value={"count": len(violations)},
                reason_code="SCHEMA_FAIL",
                detail={"violations": violations},
            )
        return GateResult(gate=self.gate_id, passed=True, value={"count": 0})


GATE = G01Schema()
