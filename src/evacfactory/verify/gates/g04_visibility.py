"""G04_visibility: Evidence visibility in ID-buffer and legend consistency."""

from __future__ import annotations

from typing import Literal

import numpy as np

from evacfactory.core.constants import VIS_MIN
from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import GateResult
from evacfactory.verify.oracle2.idbuffer import ElementIndex, rasterize


class G04Visibility(Gate):
    gate_id: str = "G04_visibility"
    level: Literal["scene", "item", "build"] = "item"

    def check(self, ctx: GateContext) -> GateResult:
        if ctx.scene is None or ctx.item is None or ctx.render_meta is None:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="VIS_FAIL",
                detail={"error": "missing scene, item, or render_meta"},
            )

        if not hasattr(ctx.scene, "rooms"):
            elem_ids = {e.id for e in ctx.render_meta.elements}
            missing = [eid for eid in ctx.item.evidence.elements if eid not in elem_ids]
            if missing:
                return GateResult(
                    gate=self.gate_id,
                    passed=False,
                    reason_code="VIS_FAIL",
                    detail={"missing_elements": missing},
                )
            return GateResult(gate=self.gate_id, passed=True, value=1.0)

        if sorted(ctx.render_meta.legend_items) != sorted(ctx.scene.legend_items):
            return GateResult(
                gate=self.gate_id,
                passed=False,
                reason_code="LEGEND_MISMATCH",
                detail={
                    "scene": ctx.scene.legend_items,
                    "meta": ctx.render_meta.legend_items,
                },
            )

        origin = (ctx.render_meta.plan_origin_px[0], ctx.render_meta.plan_origin_px[1])
        size = (ctx.render_meta.width_px, ctx.render_meta.height_px)
        idbuf, _ = rasterize(ctx.scene, ctx.render_meta.px_per_cell, origin, size)
        elem_idx = ElementIndex.from_scene(ctx.scene)
        idx_ch = (idbuf[:, :, 1].astype(np.int32) << 8) | idbuf[:, :, 2].astype(np.int32)

        # Build occlusion mask from clutter_boxes and other elements' label_boxes
        clutter_occ = np.zeros((size[1], size[0]), dtype=bool)
        for cb in ctx.render_meta.clutter_boxes:
            x0, y0, x1, y1 = cb
            clutter_occ[max(0, y0) : min(size[1], y1), max(0, x0) : min(size[0], x1)] = True

        vis_map: dict[str, float] = {}
        min_vis = 1.0
        for el in ctx.render_meta.elements:
            key = (el.kind, el.id)
            eidx = elem_idx.id_to_idx.get(key)
            if eidx is None:
                continue
            emask = idx_ch == eidx
            total_px = int(np.sum(emask))
            if total_px == 0:
                vf = 0.0
            else:
                occluded = clutter_occ.copy()
                for lb in ctx.render_meta.label_boxes:
                    if lb.element_id == el.id:
                        continue
                    x0, y0, x1, y1 = lb.bbox_px
                    occluded[max(0, y0) : min(size[1], y1), max(0, x0) : min(size[0], x1)] = True
                vis_px = int(np.sum(emask & ~occluded))
                vf = round(vis_px / float(total_px), 3)
            el.visible_frac = vf
            vis_map[el.id] = vf

        for eid in ctx.item.evidence.elements:
            vf = vis_map.get(eid, 1.0)
            min_vis = min(min_vis, vf)

        ctx.item.evidence.min_visibility = round(min_vis, 3)
        passed = min_vis >= VIS_MIN
        return GateResult(
            gate=self.gate_id,
            passed=passed,
            value=round(min_vis, 3),
            threshold=VIS_MIN,
            reason_code=None if passed else "VIS_FAIL",
        )


GATE = G04Visibility()
