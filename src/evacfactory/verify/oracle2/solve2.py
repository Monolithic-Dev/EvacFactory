"""Tier-0 skill solver for Oracle 2 using pixel-extracted Structure."""

from __future__ import annotations

import math
from typing import Any

from evacfactory.core.constants import ANS_NO_EXIT
from evacfactory.core.schemas import Persona, SkillId
from evacfactory.verify.oracle2.extract import Structure
from evacfactory.verify.oracle2.graph2 import exit_distances_px, rooms_cut_off_px


def solve(
    structure: Structure,
    skill_id: SkillId,
    persona: Persona,
    params: dict[str, Any] | None = None,
) -> Any:
    """Solve a Tier-0 skill from pixel-extracted `structure`."""
    p = params or {}
    if skill_id == SkillId.SK01_REACHABILITY:
        dists = exit_distances_px(structure, persona)
        return "Yes" if any(math.isfinite(d) for d in dists.values()) else "No"

    if skill_id in (
        SkillId.SK02_NEAREST_EXIT,
        SkillId.SK06_PERSONA_ROUTE,
        SkillId.SK07_HAZARD_ROUTE,
    ):
        dists = exit_distances_px(structure, persona)
        finite = [(d, lbl) for lbl, d in dists.items() if math.isfinite(d)]
        if not finite:
            return ANS_NO_EXIT
        finite.sort(key=lambda x: (x[0], x[1]))
        return f"Exit {finite[0][1]}"

    if skill_id == SkillId.SK04_CUTOFF_SET:
        cut_ids = sorted(rooms_cut_off_px(structure, persona))
        labels_by_room: dict[str, str] = p.get("labels_by_room", {})
        return sorted(labels_by_room.get(rid, rid) for rid in cut_ids)

    raise NotImplementedError(f"Oracle 2 does not yet support {skill_id}")
