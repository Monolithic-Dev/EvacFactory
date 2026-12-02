"""Evac family knobs, validation, tier/audited rules, and difficulty scoring."""

from __future__ import annotations

from typing import Any

import numpy as np
from pydantic import ValidationError, field_validator

from evacfactory.core.constants import BAND_EDGES
from evacfactory.core.schemas import Band, Knobs, Style


class InvalidKnob(ValueError):
    """Raised when a knob value is outside its allowed range or choice set."""

    def __init__(self, field: str, value: Any, message: str | None = None) -> None:
        self.field = field
        self.value = value
        msg = message or f"Invalid value {value!r} for knob {field!r}"
        super().__init__(msg)


class EvacKnobs(Knobs):
    """Validated knobs for the Evac floor plan family."""

    def __init__(self, **data: Any) -> None:
        try:
            super().__init__(**data)
        except ValidationError as exc:
            first = exc.errors()[0]
            loc = ".".join(str(x) for x in first.get("loc", ())) or "knobs"
            raise InvalidKnob(loc, first.get("input"), first.get("msg")) from exc

    @field_validator("n_rooms")
    @classmethod
    def _check_n_rooms(cls, v: int) -> int:
        if not (6 <= v <= 40):
            raise ValueError("n_rooms must be in [6, 40]")
        return v

    @field_validator("archetype")
    @classmethod
    def _check_archetype(cls, v: str) -> str:
        if v not in ("double_loaded", "cross", "ring"):
            raise ValueError("archetype must be double_loaded, cross, or ring")
        return v

    @field_validator("n_exits")
    @classmethod
    def _check_n_exits(cls, v: int) -> int:
        if not (1 <= v <= 5):
            raise ValueError("n_exits must be in [1, 5]")
        return v

    @field_validator("loop_density")
    @classmethod
    def _check_loop_density(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError("loop_density must be in [0.0, 1.0]")
        return v

    @field_validator("n_blocked")
    @classmethod
    def _check_n_blocked(cls, v: int) -> int:
        if not (0 <= v <= 4):
            raise ValueError("n_blocked must be in [0, 4]")
        return v

    @field_validator("n_hazards")
    @classmethod
    def _check_n_hazards(cls, v: int) -> int:
        if not (0 <= v <= 2):
            raise ValueError("n_hazards must be in [0, 2]")
        return v

    @field_validator("n_stairs")
    @classmethod
    def _check_n_stairs(cls, v: int) -> int:
        if not (0 <= v <= 2):
            raise ValueError("n_stairs must be in [0, 2]")
        return v

    @field_validator("n_extinguishers")
    @classmethod
    def _check_n_extinguishers(cls, v: int) -> int:
        if not (0 <= v <= 8):
            raise ValueError("n_extinguishers must be in [0, 8]")
        return v

    @field_validator("north_deg")
    @classmethod
    def _check_north_deg(cls, v: int) -> int:
        if v not in (0, 90, 180, 270):
            raise ValueError("north_deg must be one of 0, 90, 180, 270")
        return v

    @field_validator("clutter")
    @classmethod
    def _check_clutter(cls, v: int) -> int:
        if not (0 <= v <= 3):
            raise ValueError("clutter must be in [0, 3]")
        return v

    @field_validator("label_density")
    @classmethod
    def _check_label_density(cls, v: int) -> int:
        if not (0 <= v <= 2):
            raise ValueError("label_density must be in [0, 2]")
        return v

    @field_validator("resolution_long_side")
    @classmethod
    def _check_res(cls, v: int) -> int:
        if v not in (768, 1024, 1280, 1600, 2048):
            raise ValueError("resolution_long_side must be one of 768, 1024, 1280, 1600, 2048")
        return v

    @field_validator("degradation")
    @classmethod
    def _check_degradation(cls, v: int) -> int:
        if v not in (0, 1, 2, 3):
            raise ValueError("degradation must be in {0, 1, 2, 3}")
        return v

    @field_validator("label_lang")
    @classmethod
    def _check_lang(cls, v: str) -> str:
        if v not in ("en", "hi", "ta"):
            raise ValueError("label_lang must be en, hi, or ta")
        return v


def tier_of(knobs: EvacKnobs) -> int:
    """Return the minimum tier (0, 1, or 2) required for `knobs`."""
    if knobs.style == Style.POSTER or knobs.degradation == 3 or knobs.label_lang != "en":
        return 2
    if (
        knobs.archetype == "ring"
        or knobs.style in (Style.BLUEPRINT, Style.SKETCH)
        or knobs.degradation in (1, 2)
        or knobs.n_extinguishers > 0
    ):
        return 1
    return 0


def audited_of(knobs: EvacKnobs) -> bool:
    """Return True iff `knobs` falls within the audited set (no Tier-2 knobs)."""
    return not (knobs.degradation == 3 or knobs.label_lang != "en" or knobs.style == Style.POSTER)


def scene_difficulty(knobs: EvacKnobs) -> float:
    """Compute scene-level difficulty score in [0, 0.85] (generator-spec.md §3)."""
    return (
        0.30 * ((knobs.n_rooms - 6) / 34.0)
        + 0.20 * knobs.loop_density
        + 0.15 * (knobs.clutter / 3.0)
        + 0.10 * (min(knobs.degradation, 2) / 2.0)
        + 0.10 * (knobs.label_density / 2.0)
    )


def band_of(score: float) -> Band:
    """Map difficulty score to Band using canonical BAND_EDGES."""
    if score < BAND_EDGES[0]:
        return Band.EASY
    if score < BAND_EDGES[1]:
        return Band.MEDIUM
    return Band.HARD


def sample_knobs(
    rng: np.random.Generator,
    band: Band | None = None,
    tier: int = 0,
) -> EvacKnobs:
    """Sample EvacKnobs from defaults, optionally biased by difficulty band and tier."""
    if band == Band.EASY:
        n_rooms = int(rng.integers(6, 13))
        loop_density = float(round(rng.uniform(0.0, 0.2), 3))
        clutter = int(rng.integers(0, 2))
        label_density = int(rng.integers(0, 2))
    elif band == Band.MEDIUM:
        n_rooms = int(rng.integers(12, 23))
        loop_density = float(round(rng.uniform(0.2, 0.5), 3))
        clutter = int(rng.integers(1, 3))
        label_density = int(rng.integers(1, 3))
    elif band == Band.HARD:
        n_rooms = int(rng.integers(22, 41))
        loop_density = float(round(rng.uniform(0.4, 1.0), 3))
        clutter = int(rng.integers(2, 4))
        label_density = int(rng.integers(1, 3))
    else:
        n_rooms = int(rng.integers(8, 25))
        loop_density = float(round(rng.uniform(0.0, 0.7), 3))
        clutter = int(rng.integers(0, 3))
        label_density = 1

    archetypes = ["double_loaded", "cross"] if tier == 0 else ["double_loaded", "cross", "ring"]
    archetype = str(archetypes[int(rng.integers(0, len(archetypes)))])
    n_exits = int(rng.integers(2, 5))
    n_blocked = int(rng.integers(0, 3))
    n_hazards = int(rng.integers(0, 2))
    n_stairs = int(rng.integers(0, 2))
    lift = bool(rng.random() < 0.25)
    north_deg = int([0, 90, 180, 270][int(rng.integers(0, 4))])

    style = Style.CAD
    degradation = 0
    n_extinguishers = 0
    if tier >= 1:
        style = [Style.CAD, Style.BLUEPRINT, Style.SKETCH][int(rng.integers(0, 3))]
        degradation = int(rng.integers(0, 3))
        n_extinguishers = int(rng.integers(0, 5))

    return EvacKnobs(
        n_rooms=n_rooms,
        archetype=archetype,
        n_exits=n_exits,
        loop_density=loop_density,
        n_blocked=n_blocked,
        n_hazards=n_hazards,
        n_stairs=n_stairs,
        lift=lift,
        n_extinguishers=n_extinguishers,
        north_deg=north_deg,
        clutter=clutter,
        label_density=label_density,
        style=style,
        degradation=degradation,
    )
