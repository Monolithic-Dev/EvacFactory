"""Gauge family knobs and band sampler."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from evacfactory.core.schemas import Band, Knobs


class GaugeKnobs(Knobs):
    n_dials: int = Field(default=4, ge=3, le=9)
    clutter: int = Field(default=0, ge=0, le=2)
    resolution_long_side: int = Field(default=1024, ge=512, le=2048)
    style: Literal["cad"] = "cad"
    red_zone_prob: float = Field(default=0.5, ge=0.3, le=0.7)


def sample_knobs(rng: Any, band: Band) -> GaugeKnobs:
    if band == Band.EASY:
        n_dials = int(rng.integers(3, 5))
        clutter = 0
        red_prob = float(rng.uniform(0.3, 0.5))
    elif band == Band.MEDIUM:
        n_dials = int(rng.integers(4, 7))
        clutter = int(rng.integers(0, 2))
        red_prob = float(rng.uniform(0.4, 0.6))
    else:
        n_dials = int(rng.integers(6, 10))
        clutter = int(rng.integers(1, 3))
        red_prob = float(rng.uniform(0.5, 0.7))
    return GaugeKnobs(
        n_dials=n_dials,
        clutter=clutter,
        resolution_long_side=1024,
        style="cad",
        red_zone_prob=round(red_prob, 2),
    )
