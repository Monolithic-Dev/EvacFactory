"""Step 1: Define family-specific Knobs and band sampler."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import Band, Knobs


class TemplateKnobs(Knobs):
    """Add family-specific generation parameters here."""

    difficulty_param: int = 1


def sample_knobs(rng: Any, band: Band) -> TemplateKnobs:
    _ = rng
    return TemplateKnobs(difficulty_param=1 if band == Band.EASY else 2)
