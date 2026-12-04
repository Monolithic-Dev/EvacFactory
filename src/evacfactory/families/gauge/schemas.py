"""Gauge family schemas (isolated from frozen evac SceneSpec)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from evacfactory.core.schemas import Family, SceneSpecBase

GAUGE_SKILLS: tuple[str, ...] = (
    "gk01_read_value",
    "gk02_closest_to_red",
    "gk03_in_red_zone",
    "gk04_compare",
    "gk05_nonexistent",
    "gk06_count_red",
)


def validate_gauge_skill_id(skill_id: str) -> str:
    if skill_id not in GAUGE_SKILLS:
        raise ValueError(f"Unknown gauge skill_id: {skill_id!r}")
    return skill_id


class Dial(BaseModel):
    id: str
    label: str
    min: float
    max: float
    unit: str
    value: float
    red_lo: float
    red_hi: float
    tick: float


class GaugeScene(SceneSpecBase):
    family: Family = Family.GAUGE
    seed: int = 0
    base_seed: int = 7
    index: int = 0
    resolution_long_side: int = 1024
    knobs: dict[str, Any] = Field(default_factory=dict)
    dials: list[Dial] = Field(default_factory=list)
    clutter_seed: int = 0

    def invariant_violations(self) -> list[str]:
        errs: list[str] = []
        if not self.dials:
            errs.append("no dials in GaugeScene")
        for d in self.dials:
            if d.max <= d.min:
                errs.append(f"{d.id}: max <= min")
            if not (d.min <= d.value <= d.max):
                errs.append(f"{d.id}: value out of range")
            if d.red_hi <= d.red_lo:
                errs.append(f"{d.id}: red_hi <= red_lo")
        return errs
