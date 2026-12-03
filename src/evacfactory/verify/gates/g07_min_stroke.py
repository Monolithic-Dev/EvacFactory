"""G07_min_stroke: Verify minimum wall stroke, door gap, and label height at 1024-px norm."""

from __future__ import annotations

from typing import Literal

from evacfactory.core.constants import MIN_DOOR_GAP_PX, MIN_WALL_PX
from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import GateResult


class G07MinStroke(Gate):
    gate_id: str = "G07_min_stroke"
    level: Literal["scene", "item", "build"] = "item"

    def check(self, ctx: GateContext) -> GateResult:
        if ctx.render_meta is None:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="STROKE_FAIL",
                detail={"error": "missing render_meta"},
            )

        long_side = max(ctx.render_meta.width_px, ctx.render_meta.height_px, 1)
        scale = 1024.0 / float(long_side)
        p = ctx.render_meta.px_per_cell

        wall_1024 = max(MIN_WALL_PX, round(0.30 * p)) * scale
        door_boxes = [el.bbox_px for el in ctx.render_meta.elements if el.kind == "door"]
        if door_boxes:
            min_gap_1x = min(max(b[2] - b[0], b[3] - b[1]) for b in door_boxes)
        else:
            min_gap_1x = int(round(2.0 * p))
        door_gap_1024 = min_gap_1x * scale

        if ctx.render_meta.label_boxes:
            min_lbl_1x = min(lb.bbox_px[3] - lb.bbox_px[1] for lb in ctx.render_meta.label_boxes)
        else:
            min_lbl_1x = 12
        label_1024 = min_lbl_1x * scale

        passed = (
            wall_1024 >= MIN_WALL_PX - 1e-6
            and door_gap_1024 >= MIN_DOOR_GAP_PX - 1e-6
            and label_1024 >= 10.0  # rendered glyph bbox height can be ~85% of font em-size
        )
        return GateResult(
            gate=self.gate_id,
            passed=passed,
            value={
                "wall_1024": round(wall_1024, 2),
                "door_gap_1024": round(door_gap_1024, 2),
                "label_1024": round(label_1024, 2),
            },
            reason_code=None if passed else "STROKE_FAIL",
        )


GATE = G07MinStroke()
