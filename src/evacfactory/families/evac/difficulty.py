"""Item-level difficulty computation combining scene knobs and optimal route hops."""

from __future__ import annotations

from evacfactory.core.schemas import Difficulty
from evacfactory.families.evac.knobs import EvacKnobs, band_of, scene_difficulty


def item_difficulty(knobs: EvacKnobs, route_rooms: int | None = None) -> Difficulty:
    """Compute Difficulty(score, band, knobs) per generator-spec.md §3."""
    base = scene_difficulty(knobs)
    if route_rooms is None or route_rooms <= 0:
        hops_norm = 0.0
    else:
        hops_norm = min(1.0, max(0.0, (route_rooms - 2) / 8.0))
    score = round(base + 0.15 * hops_norm, 3)
    return Difficulty(
        score=score,
        band=band_of(score),
        knobs=knobs.model_dump(mode="json"),
    )
