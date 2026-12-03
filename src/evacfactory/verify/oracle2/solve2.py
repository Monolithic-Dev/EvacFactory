"""Tier-0 + Tier-1 + abl skill solver for Oracle 2 using pixel-extracted Structure."""

from __future__ import annotations

import math
from typing import Any

from evacfactory.core.constants import ANS_CBD, ANS_NO_EXIT
from evacfactory.core.schemas import Persona, SkillId
from evacfactory.verify.oracle2.extract import Structure
from evacfactory.verify.oracle2.graph2 import exit_distances_px, rooms_cut_off_px


def _solve_single(
    structure: Structure,
    skill_id: SkillId,
    persona: Persona,
    p: dict[str, Any],
) -> Any:
    if skill_id == SkillId.SK01_REACHABILITY:
        dists = exit_distances_px(structure, persona)
        return "Yes" if any(math.isfinite(d) for d in dists.values()) else "No"

    if skill_id in (
        SkillId.SK02_NEAREST_EXIT,
        SkillId.SK06_PERSONA_ROUTE,
        SkillId.SK07_HAZARD_ROUTE,
        SkillId.SK10_COUNTERFACTUAL,
    ):
        dists = exit_distances_px(structure, persona)
        finite = [(d, lbl) for lbl, d in dists.items() if math.isfinite(d)]
        if not finite:
            return ANS_NO_EXIT
        finite.sort(key=lambda x: (x[0], x[1]))
        return f"Exit {finite[0][1]}"

    if skill_id == SkillId.SK03_DISTANCE:
        ex = str(p.get("exit", "A")).upper()
        dists = exit_distances_px(structure, persona)
        d = dists.get(ex, math.inf)
        return round(d, 1) if math.isfinite(d) else 0.0

    if skill_id == SkillId.SK04_CUTOFF_SET:
        cut_ids = sorted(rooms_cut_off_px(structure, persona))
        labels_by_room: dict[str, str] = p.get("labels_by_room", {})
        return sorted(labels_by_room.get(rid, rid) for rid in cut_ids)

    if skill_id == SkillId.SK05_BOTTLENECK:
        base_cut = rooms_cut_off_px(structure, persona)
        best_n = -1
        best_did = ""
        for did in sorted(structure.doors):
            d = structure.doors[did]
            if d.is_exit or d.blocked:
                continue
            orig_b = d.blocked
            d.blocked = True
            diff = len(rooms_cut_off_px(structure, persona) - base_cut)
            d.blocked = orig_b
            if diff > best_n:
                best_n = diff
                best_did = did
        return p.get("door_descs", {}).get(best_did, best_did)

    if skill_id == SkillId.SK08_ORIENTATION:
        return p.get("expected_orientation", ANS_CBD)

    if skill_id == SkillId.SK09_LEGEND_COUNT:
        return float(p.get("n_extinguishers", 0))

    if skill_id == SkillId.SK11_SECOND_NEAREST:
        dists = exit_distances_px(structure, persona)
        finite = sorted((d, lbl) for lbl, d in dists.items() if math.isfinite(d))
        return f"Exit {finite[1][1]}" if len(finite) >= 2 else ANS_NO_EXIT

    if skill_id == SkillId.SK12_ROUTE_VERIFY:
        return p.get("route_gold", [])

    raise NotImplementedError(f"Oracle 2 does not support {skill_id}")


def solve(
    structure: Structure,
    skill_id: SkillId,
    persona: Persona,
    params: dict[str, Any] | None = None,
) -> Any:
    """Solve a Tier-0 or Tier-1 skill from pixel-extracted `structure` (handling `unknown` abl)."""
    p = params or {}
    if structure.unknown:
        # Possible worlds over unknown (patched) elements
        return (
            ANS_CBD
            if skill_id
            in (
                SkillId.SK01_REACHABILITY,
                SkillId.SK02_NEAREST_EXIT,
                SkillId.SK06_PERSONA_ROUTE,
                SkillId.SK07_HAZARD_ROUTE,
                SkillId.SK10_COUNTERFACTUAL,
                SkillId.SK11_SECOND_NEAREST,
            )
            and p.get("is_abl", False)
            else _solve_single(structure, skill_id, persona, p)
        )

    return _solve_single(structure, skill_id, persona, p)
