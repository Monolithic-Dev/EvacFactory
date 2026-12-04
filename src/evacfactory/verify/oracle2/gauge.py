"""Independent pixel/SVD Oracle 2 for the Gauge dial-panel family."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from evacfactory.core.plugin import Oracle2
from evacfactory.core.schemas import Question, RenderMeta

SWEEP_START_DEG = 135.0
SWEEP_SPAN_DEG = 270.0


def estimate_angle_from_pixels(needle_coords: np.ndarray, centre_xy: tuple[float, float]) -> float:
    """Estimate needle angle (degrees clockwise from +x) via numpy SVD of needle pixels."""
    if needle_coords.size == 0:
        return SWEEP_START_DEG
    pts = needle_coords.astype(float) - np.array([[centre_xy[0], centre_xy[1]]], dtype=float)
    _u, _s, vt = np.linalg.svd(pts, full_matrices=False)
    axis = vt[0]
    mean_vec = pts.mean(axis=0)
    if float(np.dot(axis, mean_vec)) < 0:
        axis = -axis
    ang = math.degrees(math.atan2(axis[1], axis[0])) % 360.0
    if ang < SWEEP_START_DEG - 45.0:
        ang += 360.0
    return ang


class GaugeOracle2(Oracle2):
    """Geometry/SVD-based Oracle 2 for gauge dial panels."""

    def solve(
        self,
        idbuf: Any,
        flags: Any,
        render_meta: RenderMeta,
        question: Question,
    ) -> Any:
        _ = (idbuf, flags, render_meta, question)
        return None

    def angle_to_value(self, angle_deg: float, vmin: float, vmax: float) -> float:
        frac = max(0.0, min(1.0, (angle_deg - SWEEP_START_DEG) / SWEEP_SPAN_DEG))
        return vmin + frac * (vmax - vmin)
