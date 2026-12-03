"""G11_twin_validity: Validate flip, dist, abl, and abl_ctrl twin invariants."""

from __future__ import annotations

from typing import Literal

from evacfactory.core.constants import ANS_CBD, FLIP_MAX_DIFF_FRAC
from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import GateResult, Variant


class G11TwinValidity(Gate):
    gate_id: str = "G11_twin_validity"
    level: Literal["scene", "item", "build"] = "item"

    def check(self, ctx: GateContext) -> GateResult:
        if ctx.item is None or ctx.scene is None:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="TWIN_FAIL",
                detail={"sub_code": "missing_context"},
            )

        var = ctx.item.variant
        if var == Variant.ORIG:
            return GateResult(gate=self.gate_id, passed=True)

        orig_ans = ctx.item.answer_aux.get("orig_answer")
        if var == Variant.FLIP:
            if orig_ans is not None and ctx.item.answer == orig_ans:
                return GateResult(
                    gate=self.gate_id,
                    passed=False,
                    reason_code="TWIN_FAIL",
                    detail={"sub_code": "flip_gold_unchanged"},
                )
            diff_frac = ctx.item.answer_aux.get("flip_diff_frac", 0.0)
            if isinstance(diff_frac, (int, float)) and diff_frac > FLIP_MAX_DIFF_FRAC:
                return GateResult(
                    gate=self.gate_id,
                    passed=False,
                    value=diff_frac,
                    threshold=FLIP_MAX_DIFF_FRAC,
                    reason_code="TWIN_FAIL",
                    detail={"sub_code": "flip_locality_exceeded"},
                )
            return GateResult(gate=self.gate_id, passed=True)

        if var in (Variant.DIST, Variant.ABL_CTRL):
            if orig_ans is not None and ctx.item.answer != orig_ans:
                return GateResult(
                    gate=self.gate_id,
                    passed=False,
                    reason_code="TWIN_FAIL",
                    detail={"sub_code": f"{var.value}_gold_changed"},
                )
            return GateResult(gate=self.gate_id, passed=True)

        if var == Variant.ABL:
            if ctx.item.answer != ANS_CBD:
                return GateResult(
                    gate=self.gate_id,
                    passed=False,
                    reason_code="TWIN_FAIL",
                    detail={"sub_code": "abl_not_cbd"},
                )
            if ctx.scene.patch is None:
                return GateResult(
                    gate=self.gate_id,
                    passed=False,
                    reason_code="TWIN_FAIL",
                    detail={"sub_code": "abl_missing_patch"},
                )
            return GateResult(gate=self.gate_id, passed=True)

        return GateResult(gate=self.gate_id, passed=True)


GATE = G11TwinValidity()
