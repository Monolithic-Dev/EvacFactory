"""G08_balance: Build-level class uniformity, option position, and decoy/persona quotas."""

from __future__ import annotations

from collections import Counter
from typing import Literal

from scipy.stats import chisquare

from evacfactory.core.constants import ANS_NO_EXIT, BALANCE_P_MIN
from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import Band, GateResult, SkillId, Variant


class G08Balance(Gate):
    gate_id: str = "G08_balance"
    level: Literal["scene", "item", "build"] = "build"

    def check(self, ctx: GateContext) -> GateResult:
        items = [item for item in ctx.accepted_items if item.variant == Variant.ORIG]
        if not items:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="BALANCE_FAIL",
                detail={"error": "no accepted items"},
            )

        by_skill: dict[SkillId, list] = {}
        for it in items:
            by_skill.setdefault(it.skill_id, []).append(it)

        instructions: dict[str, dict[str, object]] = {}
        failures: list[str] = []

        for sid, sitems in by_skill.items():
            # 1. Option position uniformity for choice/yes_no with >= 20 items
            pos_counts: Counter[int] = Counter()
            for it in sitems:
                if it.options and it.answer in it.options:
                    pos_counts[it.options.index(it.answer)] += 1
            if len(pos_counts) >= 2 and sum(pos_counts.values()) >= 20:
                _, p_pos = chisquare(list(pos_counts.values()))
                if float(p_pos) < BALANCE_P_MIN:
                    failures.append(f"{sid.value}:option_pos_p={p_pos:.4f}")
                    instructions[sid.value] = {"need_more": ["rebalance_option_pos"]}

            # 2. ANS_NO_EXIT cap
            if sid in (
                SkillId.SK02_NEAREST_EXIT,
                SkillId.SK06_PERSONA_ROUTE,
                SkillId.SK07_HAZARD_ROUTE,
            ):
                cap = 0.15 if sid == SkillId.SK06_PERSONA_ROUTE else 0.10
                no_exit_n = sum(1 for it in sitems if it.answer == ANS_NO_EXIT)
                if len(sitems) >= 10 and (no_exit_n / len(sitems)) > cap + 0.05:
                    failures.append(f"{sid.value}:no_exit_rate={no_exit_n / len(sitems):.2f}")

                # Decoy quota in medium/hard
                mh = [it for it in sitems if it.difficulty.band in (Band.MEDIUM, Band.HARD)]
                if len(mh) >= 20:
                    decoy_rate = sum(1 for it in mh if it.shortcut.euclid_differs) / len(mh)
                    if decoy_rate < 0.50:
                        instructions.setdefault(sid.value, {})["need_more_decoys"] = True

        passed = len(failures) == 0
        return GateResult(
            gate=self.gate_id,
            passed=passed,
            value={"n_items": len(items), "failures": failures},
            threshold=BALANCE_P_MIN,
            reason_code=None if passed else "BALANCE_FAIL",
            detail={"instructions": instructions} if instructions else None,
        )


GATE = G08Balance()
