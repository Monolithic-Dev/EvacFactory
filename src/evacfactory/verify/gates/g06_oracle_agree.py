"""G06_oracle_agree: Compare Oracle 1 answer against pixel-derived Oracle 2."""

from __future__ import annotations

from typing import Literal

from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import Family, GateResult, Question
from evacfactory.core.version import git_short_hash
from evacfactory.verify.oracle2 import Oracle2Impl
from evacfactory.verify.oracle2.compare import compare_answers
from evacfactory.verify.oracle2.gauge import GaugeOracle2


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
            if ctx.item.family == Family.GAUGE:
                if ctx.image_path is None:
                    raise ValueError("Missing gauge image path")
                item = ctx.item
                question = Question(
                    skill_id=item.skill_id,
                    question_text=item.question_text,
                    answer_type=item.answer_type,
                    options=item.options,
                    persona=item.persona,
                )
                gauge = GaugeOracle2()
                o2_ans = gauge.answer_from_image(ctx.image_path, ctx.render_meta, question)
                o2_ver = git_short_hash()
                agree = all(
                    gauge.agrees(question, ctx.render_meta, gold, o2_ans)
                    for gold in (item.answer, item.oracle.o1_answer)
                )
                detail = {"a1": item.oracle.o1_answer, "a2": o2_ans}
            elif ctx.idbuf_path is None:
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
        if ctx.item.family != Family.GAUGE:
            cmp = compare_answers(
                ctx.item.skill_id, ctx.item.answer_type, ctx.item.oracle.o1_answer, o2_ans
            )
            agree, detail = cmp.agree, cmp.detail
        ctx.item.oracle.o2_answer = o2_ans
        ctx.item.oracle.agree = agree
        ctx.item.oracle.o2_version = o2_ver
        ctx.item.oracle.o2_status = "implemented"

        return GateResult(
            gate=self.gate_id,
            passed=agree,
            reason_code=None if agree else "O2_DISAGREE",
            detail=detail,
        )


GATE = G06OracleAgree()
