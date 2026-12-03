"""G03_margin: Recompute best vs runner-up margin using Oracle 2 distances."""

from __future__ import annotations

import math
from typing import Literal

from evacfactory.core.constants import MARGIN_ABS_M, MARGIN_REL
from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import GateResult, SkillId
from evacfactory.verify.oracle2 import Oracle2Impl
from evacfactory.verify.oracle2.graph2 import exit_distances_px

MARGIN_SKILLS = frozenset(
    {
        SkillId.SK02_NEAREST_EXIT,
        SkillId.SK06_PERSONA_ROUTE,
        SkillId.SK07_HAZARD_ROUTE,
        SkillId.SK10_COUNTERFACTUAL,
        SkillId.SK11_SECOND_NEAREST,
    }
)


class G03Margin(Gate):
    gate_id: str = "G03_margin"
    level: Literal["scene", "item", "build"] = "item"

    def check(self, ctx: GateContext) -> GateResult:
        if ctx.item is None or ctx.scene is None:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="MARGIN_FAIL",
                detail={"error": "missing scene or item"},
            )
        if ctx.item.skill_id not in MARGIN_SKILLS:
            return GateResult(gate=self.gate_id, passed=True)

        if ctx.render_meta is not None:
            structure = Oracle2Impl().extract_for_scene(ctx.scene, ctx.render_meta)
            dists = exit_distances_px(structure, ctx.item.persona)
            source = "o2"
        else:
            all_d = ctx.item.answer_aux.get("all_distances") or {}
            dists = {k: (float(v) if v is not None else math.inf) for k, v in all_d.items()}
            source = "o1"

        finite = sorted(d for d in dists.values() if math.isfinite(d))
        if len(finite) < 2:
            return GateResult(
                gate=self.gate_id,
                passed=True,
                value={"source": source, "n_finite": len(finite)},
            )

        best, runner_up = finite[0], finite[1]
        gap = runner_up - best
        thresh = max(MARGIN_ABS_M, MARGIN_REL * best)
        passed = gap + 1e-9 >= thresh
        return GateResult(
            gate=self.gate_id,
            passed=passed,
            value=round(gap, 3),
            threshold=round(thresh, 3),
            reason_code=None if passed else "MARGIN_FAIL",
            detail={"source": source, "best": round(best, 3), "runner_up": round(runner_up, 3)},
        )


GATE = G03Margin()
