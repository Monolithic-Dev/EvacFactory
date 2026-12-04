"""G06_oracle_agree: Compare Oracle 1 answer against pixel-derived Oracle 2."""

from __future__ import annotations

from typing import Literal

from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import GateResult
from evacfactory.verify.oracle2 import Oracle2Impl
from evacfactory.verify.oracle2.compare import compare_answers


class G06OracleAgree(Gate):
    gate_id: str = "G06_oracle_agree"
    level: Literal["scene", "item", "build"] = "item"

    def check(self, ctx: GateContext) -> GateResult:
        if ctx.scene is None or ctx.item is None or ctx.render_meta is None:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="O2_DISAGREE",
                detail={"error": "missing scene, item, or render_meta"},
            )

        o2 = Oracle2Impl()
        try:
            if ctx.idbuf_path is None:
                o2_ans, o2_ver = o2.answer_for_item(ctx.item, ctx.scene, ctx.render_meta)
            else:
                o2_ans, o2_ver = o2.answer_for_item(
                    ctx.item, ctx.scene, ctx.render_meta, idbuf_path=ctx.idbuf_path
                )
        except (OSError, ValueError) as error:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="O2_INPUT_INVALID",
                detail={"error": str(error)},
            )
        cmp = compare_answers(
            ctx.item.skill_id,
            ctx.item.answer_type,
            ctx.item.oracle.o1_answer,
            o2_ans,
        )
        ctx.item.oracle.o2_answer = o2_ans
        ctx.item.oracle.agree = cmp.agree
        ctx.item.oracle.o2_version = o2_ver
        ctx.item.oracle.o2_status = "implemented"

        return GateResult(
            gate=self.gate_id,
            passed=cmp.agree,
            reason_code=None if cmp.agree else "O2_DISAGREE",
            detail=cmp.detail,
        )


GATE = G06OracleAgree()
