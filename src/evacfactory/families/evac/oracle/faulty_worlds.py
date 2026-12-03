"""Faulty world models for counterfactual failure attribution (question-oracle-spec.md §9)."""

from __future__ import annotations

import math
from typing import Any

import networkx as nx

from evacfactory.core.constants import CELL_M
from evacfactory.core.schemas import Item, MarkerKind, Persona, RoomKind, SceneSpec, SkillId
from evacfactory.families.evac.oracle.graph import (
    door_midpoint,
    euclid_nearest_exit,
    exit_distances,
)


def _norm(s: Any) -> str:
    return " ".join(str(s).strip().casefold().split())


def fm_ignore_blocked(scene: SceneSpec, persona: Persona) -> str | None:
    """Nearest exit if all blocked doors/exits are treated as open."""
    edited = scene.model_copy(deep=True)
    for d in edited.doors:
        d.blocked = False
    dists = exit_distances(edited, persona=persona)
    finite = [(d, lbl) for lbl, d in dists.items() if math.isfinite(d)]
    return f"Exit {min(finite)[1]}" if finite else None


def fm_ignore_hazard(scene: SceneSpec, persona: Persona) -> str | None:
    """Nearest exit if fire hazards are ignored."""
    edited = scene.model_copy(deep=True)
    for r in edited.rooms:
        r.hazard = None
    dists = exit_distances(edited, persona=persona)
    finite = [(d, lbl) for lbl, d in dists.items() if math.isfinite(d)]
    return f"Exit {min(finite)[1]}" if finite else None


def fm_euclid(scene: SceneSpec) -> str | None:
    lbl = euclid_nearest_exit(scene)
    return f"Exit {lbl}" if lbl else None


def fm_ignore_persona(scene: SceneSpec) -> str | None:
    """Nearest exit using default persona instead of wheelchair."""
    dists = exit_distances(scene, persona=Persona.DEFAULT)
    finite = [(d, lbl) for lbl, d in dists.items() if math.isfinite(d)]
    return f"Exit {min(finite)[1]}" if finite else None


def fm_fewest_rooms(scene: SceneSpec, persona: Persona) -> str | None:
    """Exit reachable in fewest room-to-room hops rather than metres."""
    from evacfactory.families.evac.oracle.persona import exit_allowed, room_allowed, rules_for

    rules = rules_for(persona)
    sm = next((m for m in scene.markers if m.kind == MarkerKind.YOU_ARE_HERE), None)
    if sm is None:
        return None
    g = nx.Graph()
    allowed = {r.id for r in scene.rooms if room_allowed(r, rules)}
    if sm.room_id not in allowed:
        return None
    for d in scene.doors:
        if d.b == "OUT":
            if exit_allowed(d, rules) and d.a in allowed and d.exit_label:
                g.add_edge(d.a, f"OUT_{d.exit_label}")
        elif not d.blocked and d.a in allowed and d.b in allowed:
            g.add_edge(d.a, d.b)
    if sm.room_id not in g:
        return None
    lengths = nx.single_source_shortest_path_length(g, sm.room_id)
    best: tuple[int, str] | None = None
    for d in scene.doors:
        if d.b == "OUT" and d.exit_label:
            node = f"OUT_{d.exit_label}"
            if node in lengths:
                cand = (int(lengths[node]), d.exit_label)
                if best is None or cand < best:
                    best = cand
    return f"Exit {best[1]}" if best else None


def fm_first_option(item: Item) -> str | None:
    return item.options[0] if item.options else None


def fm_last_option(item: Item) -> str | None:
    return item.options[-1] if item.options else None


def attribute(item: Item, scene: SceneSpec | None, pred: Any) -> list[str]:
    """Return all faulty-world labels whose answer equals `pred`, or ['FM_UNKNOWN']."""
    if not isinstance(pred, str) or scene is None:
        return ["FM_UNKNOWN"]
    np_ = _norm(pred)
    modes: list[str] = []

    if item.skill_id in (
        SkillId.SK02_NEAREST_EXIT,
        SkillId.SK06_PERSONA_ROUTE,
        SkillId.SK07_HAZARD_ROUTE,
        SkillId.SK10_COUNTERFACTUAL,
        SkillId.SK11_SECOND_NEAREST,
    ):
        checks = [
            ("FM_IGNORE_BLOCKED", fm_ignore_blocked(scene, item.persona)),
            ("FM_IGNORE_HAZARD", fm_ignore_hazard(scene, item.persona)),
            ("FM_EUCLID", fm_euclid(scene)),
            (
                "FM_IGNORE_PERSONA",
                fm_ignore_persona(scene) if item.persona == Persona.WHEELCHAIR else None,
            ),
            ("FM_FEWEST_ROOMS", fm_fewest_rooms(scene, item.persona)),
            ("FM_FIRST_OPTION", fm_first_option(item)),
            ("FM_LAST_OPTION", fm_last_option(item)),
        ]
        for name, val in checks:
            if val is not None and _norm(val) == np_:
                modes.append(name)

    _ = (CELL_M, RoomKind, door_midpoint)
    return modes or ["FM_UNKNOWN"]
