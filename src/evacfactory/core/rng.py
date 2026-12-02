"""Deterministic seeded RNG streams for EvacFactory."""

from dataclasses import dataclass
from hashlib import sha256

import numpy as np


def scene_seed(base_seed: int, index: int) -> int:
    """Derive a deterministic 32-bit scene seed from (base_seed, index)."""
    digest = sha256(f"{base_seed}:{index}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


@dataclass
class Streams:
    """Six independent PCG64 streams for the stages of a scene."""

    layout: np.random.Generator
    doors: np.random.Generator
    hazards: np.random.Generator
    labels: np.random.Generator
    questions: np.random.Generator
    render: np.random.Generator


def make_streams(seed: int) -> Streams:
    """Create six independent PCG64 generators from a single scene seed."""
    children = np.random.SeedSequence(seed).spawn(6)
    gens = [np.random.Generator(np.random.PCG64(child)) for child in children]
    return Streams(
        layout=gens[0],
        doors=gens[1],
        hazards=gens[2],
        labels=gens[3],
        questions=gens[4],
        render=gens[5],
    )
