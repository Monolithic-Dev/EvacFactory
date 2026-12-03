"""G12_determinism: Re-render and re-solve sample items to verify determinism."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Literal

import numpy as np

from evacfactory.core.plugin import Gate, GateContext, get_plugin
from evacfactory.core.schemas import GateResult, Question


class G12Determinism(Gate):
    gate_id: str = "G12_determinism"
    level: Literal["scene", "item", "build"] = "build"

    def check(self, ctx: GateContext) -> GateResult:
        items = ctx.accepted_items
        scenes = ctx.accepted_scenes
        if not items:
            return GateResult(gate=self.gate_id, passed=True, value={"checked": 0})

        rng = np.random.default_rng(42)
        sample_idx = rng.choice(len(items), size=min(20, len(items)), replace=False)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            for idx in sample_idx:
                it = items[int(idx)]
                sc = scenes.get(it.scene_id)
                if sc is None:
                    continue
                plugin = get_plugin(it.family.value)
                # Re-run Oracle 1
                q = Question(
                    skill_id=it.skill_id,
                    persona=it.persona,
                    question_text=it.question_text,
                    answer_type=it.answer_type,
                    options=it.options,
                )
                g1 = plugin.oracle1(sc, q)
                if g1.answer != it.oracle.o1_answer:
                    return GateResult(
                        gate=self.gate_id,
                        passed=False,
                        reason_code="NONDETERMINISM",
                        detail={"item_id": it.item_id, "cause": "oracle1"},
                    )
                # Re-render if image_sha256 is recorded
                if it.image_sha256:
                    res = plugin.render(sc, tmp_dir)
                    if res.image_sha256 != it.image_sha256:
                        return GateResult(
                            gate=self.gate_id,
                            passed=False,
                            reason_code="NONDETERMINISM",
                            detail={"item_id": it.item_id, "cause": "render_sha256"},
                        )

        return GateResult(gate=self.gate_id, passed=True, value={"checked": len(sample_idx)})


GATE = G12Determinism()
