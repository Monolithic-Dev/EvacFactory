"""G10_lexical_leak: Permutation-tested mutual information between template/tokens and gold."""

from __future__ import annotations

import math
from collections import Counter
from typing import Literal

import numpy as np

from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import GateResult, SkillId


def _mutual_info(xs: list[str], ys: list[str]) -> float:
    n = len(xs)
    if n == 0:
        return 0.0
    cx = Counter(xs)
    cy = Counter(ys)
    cxy = Counter(zip(xs, ys, strict=True))
    mi = 0.0
    for (x, y), k in cxy.items():
        pxy = k / n
        px = cx[x] / n
        py = cy[y] / n
        mi += pxy * math.log2(pxy / (px * py))
    return max(0.0, mi)


class G10LexicalLeak(Gate):
    gate_id: str = "G10_lexical_leak"
    level: Literal["scene", "item", "build"] = "build"

    def check(self, ctx: GateContext) -> GateResult:
        items = ctx.accepted_items
        if len(items) < 20:
            return GateResult(gate=self.gate_id, passed=True, value={"checked_skills": 0})

        rng = np.random.default_rng(7)
        by_skill: dict[SkillId, list] = {}
        for it in items:
            by_skill.setdefault(it.skill_id, []).append(it)

        pvals: list[tuple[str, float]] = []
        for sid, sitems in sorted(by_skill.items(), key=lambda x: x[0].value):
            if len(sitems) < 20:
                continue
            ys = [str(it.answer) for it in sitems]
            # Check template_id or first-5-token prefix
            xs = [
                str(it.answer_aux.get("template_id") or " ".join(it.question_text.split()[:5]))
                for it in sitems
            ]
            if len(set(xs)) < 2 or len(set(ys)) < 2:
                continue
            obs = _mutual_info(xs, ys)
            y_arr = np.array(ys, dtype=object)
            ge_count = 0
            n_perm = 200
            for _ in range(n_perm):
                perm_y = rng.permutation(y_arr).tolist()
                if _mutual_info(xs, perm_y) >= obs - 1e-12:
                    ge_count += 1
            p = (ge_count + 1) / (n_perm + 1)
            pvals.append((sid.value, p))

        # Holm-Bonferroni correction at alpha = 0.01
        pvals.sort(key=lambda x: x[1])
        m = len(pvals)
        leaking: list[dict[str, object]] = []
        for rank, (sname, p) in enumerate(pvals):
            adj_alpha = 0.01 / max(1, m - rank)
            if p < adj_alpha:
                leaking.append({"skill": sname, "p": round(p, 4), "threshold": round(adj_alpha, 4)})
            else:
                break

        passed = len(leaking) == 0
        return GateResult(
            gate=self.gate_id,
            passed=passed,
            value={"n_tested": m, "leaking": leaking},
            threshold=0.01,
            reason_code=None if passed else "LEXICAL_LEAK",
            detail={"leaking": leaking} if leaking else None,
        )


GATE = G10LexicalLeak()
