"""G02_precondition: Re-check skill preconditions on the stored scene."""

from __future__ import annotations

from typing import Literal

from evacfactory.core.plugin import Gate, GateContext, get_plugin
from evacfactory.core.schemas import GateResult


class G02Precondition(Gate):
    gate_id: str = "G02_precondition"
    level: Literal["scene", "item", "build"] = "item"

    def check(self, ctx: GateContext) -> GateResult:
        if ctx.scene is None or ctx.item is None:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="PRECOND_FAIL",
                detail={"error": "missing scene or item"},
            )
        plugin = get_plugin(ctx.item.family.value)
        skill = next((s for s in plugin.skills() if s.skill_id == ctx.item.skill_id), None)
        if skill is None:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="PRECOND_FAIL",
                detail={"error": f"unknown skill {ctx.item.skill_id}"},
            )
        reasons = skill.preconditions(ctx.scene)
        if reasons:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="PRECOND_FAIL",
                detail={"reasons": reasons},
            )
        return GateResult(gate=self.gate_id, passed=True)


GATE = G02Precondition()
