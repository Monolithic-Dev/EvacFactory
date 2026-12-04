"""Independent pixel/SVD Oracle 2 for the Gauge dial-panel family."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from evacfactory.core.constants import ANS_CBD
from evacfactory.core.plugin import Oracle2
from evacfactory.core.schemas import Question, RenderMeta

SWEEP_START_DEG = 135.0
SWEEP_SPAN_DEG = 270.0


def _sweep_angle(angle: float) -> float:
    return (angle - 90.0) % 360.0 + 90.0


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
    return _sweep_angle(ang)


@dataclass(frozen=True)
class DialReading:
    minimum: float
    maximum: float
    fraction: float
    red_start: float
    red_end: float

    @property
    def red_distance(self) -> float:
        return max(0.0, self.red_start - self.fraction, self.fraction - self.red_end)


def _scale(render_meta: RenderMeta, dial_id: str) -> tuple[str, float, float]:
    captions: list[str] = []
    ticks: list[float] = []
    for box in render_meta.label_boxes:
        if box.element_id != dial_id:
            continue
        caption = re.fullmatch(r"(.+) \([^)]+\)", box.text)
        if caption:
            captions.append(caption[1])
        else:
            ticks.append(float(box.text))
    if len(captions) != 1 or len(set(ticks)) < 2:
        raise ValueError(f"Missing caption or numeric scale for dial {dial_id}")
    return captions[0], min(ticks), max(ticks)


def _named_label(question: Question, labels: list[str]) -> str:
    return next(
        (
            label
            for label in labels
            if re.search(rf"\b{re.escape(label)}\b", question.question_text)
        ),
        "",
    )


class GaugeOracle2(Oracle2):
    """Geometry/SVD-based Oracle 2 for gauge dial panels."""

    def solve(
        self,
        idbuf: Any,
        flags: Any,
        render_meta: RenderMeta,
        question: Question,
    ) -> Any:
        # Gauge uses the presentation PNG directly. No scene or needle metadata is needed.
        pixels = np.asarray(idbuf)
        if pixels.shape != (render_meta.height_px, render_meta.width_px, 3):
            raise ValueError("Expected a gauge RGB image matching the render metadata")
        readings: dict[str, DialReading] = {}
        for element in render_meta.elements:
            if element.kind != "dial":
                continue
            label, low, high = _scale(render_meta, element.id)
            left, top, right, bottom = element.bbox_px
            if not (0 <= left < right < pixels.shape[1] and 0 <= top < bottom < pixels.shape[0]):
                raise ValueError(f"Invalid dial bounds: {element.id}")
            crop = pixels[top : bottom + 1, left : right + 1]
            centre = ((right - left) / 2, (bottom - top) / 2)
            radius = min(centre)
            red = (crop[:, :, 0] > 150) & (crop[:, :, 1] < 85) & (crop[:, :, 2] < 85)
            y, x = np.nonzero(red)
            distance = np.hypot(x - centre[0], y - centre[1])
            inside = distance < radius - 30
            needle = np.column_stack((x[inside], y[inside]))
            arc_angles = np.degrees(np.arctan2(y[~inside] - centre[1], x[~inside] - centre[0]))
            if len(needle) < 3 or len(arc_angles) < 3:
                raise ValueError(f"Cannot locate needle or red band for dial {element.id}")
            angle = estimate_angle_from_pixels(needle, centre)
            arc_angles = (arc_angles - 90.0) % 360.0 + 90.0
            readings[label] = DialReading(
                low,
                high,
                self.angle_to_value(angle, 0, 1),
                self.angle_to_value(float(arc_angles.min()), 0, 1),
                self.angle_to_value(float(arc_angles.max()), 0, 1),
            )
        if not readings:
            raise ValueError("Gauge metadata contains no dials")

        skill = str(question.skill_id)
        if skill == "gk02_closest_to_red":
            return min(readings, key=lambda label: (readings[label].red_distance, label))
        if skill == "gk06_count_red":
            return sum(reading.red_distance == 0 for reading in readings.values())
        if skill == "gk04_compare":
            candidates = [label for label in (question.options or []) if label in readings]
            if len(candidates) != 2:
                raise ValueError("Gauge comparison requires exactly two named dials")
            first, second = candidates
            gap = readings[first].fraction - readings[second].fraction
            return ANS_CBD if abs(gap) < 0.005 else (first if gap > 0 else second)
        label = _named_label(question, list(readings))
        if not label:
            return ANS_CBD
        reading = readings[label]
        if skill in ("gk01_read_value", "gk05_nonexistent"):
            return round(
                reading.minimum + reading.fraction * (reading.maximum - reading.minimum), 2
            )
        if skill == "gk03_in_red_zone":
            return "yes" if reading.red_distance == 0 else "no"
        raise ValueError(f"Unknown gauge skill: {skill}")

    def angle_to_value(self, angle_deg: float, vmin: float, vmax: float) -> float:
        frac = max(0.0, min(1.0, (angle_deg - SWEEP_START_DEG) / SWEEP_SPAN_DEG))
        return vmin + frac * (vmax - vmin)

    def answer_from_image(self, path: Path, render_meta: RenderMeta, question: Question) -> Any:
        with Image.open(path) as image:
            return self.solve(np.asarray(image.convert("RGB")), None, render_meta, question)

    def agrees(self, question: Question, meta: RenderMeta, gold: Any, answer: Any) -> bool:
        if str(question.skill_id) == "gk01_read_value":
            scales = [
                _scale(meta, element.id) for element in meta.elements if element.kind == "dial"
            ]
            label = _named_label(question, [entry[0] for entry in scales])
            for dial, low, high in scales:
                if dial == label:
                    return (
                        isinstance(gold, (int, float))
                        and isinstance(answer, (int, float))
                        and abs(gold - answer) <= 0.02 * (high - low)
                    )
            return False
        return gold == answer
