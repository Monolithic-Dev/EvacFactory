"""Possible-worlds enumeration for ablation (`abl`, `abl_ctrl`) variants."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import Persona, Question, RoomKind, SceneSpec
from evacfactory.families.evac.oracle.graph import Overrides


def worlds_for(scene: SceneSpec, element_id: str) -> list[Overrides]:
    """Return the two possible-world Overrides for `element_id`."""
    for d in scene.doors:
        if d.id == element_id:
            if d.b == "OUT":
                # Open vs blocked (and step_free if relevant)
                return [Overrides(), Overrides(toggle_blocked={element_id})]
            return [Overrides(), Overrides(toggle_blocked={element_id})]

    for r in scene.rooms:
        if r.id == element_id and r.kind in (RoomKind.ROOM, RoomKind.LOBBY):
            if r.hazard == "fire":
                return [Overrides(), Overrides(remove_hazard={element_id})]
            return [Overrides(), Overrides(add_hazard={element_id})]

    return [Overrides()]


def _solve_with_override(
    skill: Any,
    scene: SceneSpec,
    question: Question,
    ov: Overrides,
) -> Any:
    edited = scene.model_copy(deep=True)
    for d in edited.doors:
        if d.id in ov.toggle_blocked:
            d.blocked = not d.blocked
        if d.id in ov.set_step_free:
            d.step_free = ov.set_step_free[d.id]
    for r in edited.rooms:
        if r.id in ov.add_hazard:
            r.hazard = "fire"
        if r.id in ov.remove_hazard:
            r.hazard = None
    return skill.solve(edited, question).answer


def answers_across_states(
    skill: Any,
    scene: SceneSpec,
    question: Question,
    element_id: str,
) -> set[Any]:
    """Evaluate `skill` across all possible worlds for `element_id`."""
    worlds = worlds_for(scene, element_id)
    out: set[Any] = set()
    for ov in worlds:
        ans = _solve_with_override(skill, scene, question, ov)
        out.add(tuple(ans) if isinstance(ans, list) else ans)
    return out


def decisive_elements(
    skill: Any,
    scene: SceneSpec,
    question: Question,
) -> list[str]:
    """Return element IDs whose two possible-world states yield different answers."""
    decisive: list[str] = []
    for d in sorted(scene.doors, key=lambda x: x.id):
        if d.kind == "opening":
            continue
        if len(answers_across_states(skill, scene, question, d.id)) > 1:
            decisive.append(d.id)
    return decisive


def irrelevant_elements(
    skill: Any,
    scene: SceneSpec,
    question: Question,
) -> list[str]:
    """Return door IDs whose two states yield identical answers."""
    irrel: list[str] = []
    for d in sorted(scene.doors, key=lambda x: x.id):
        if d.kind == "opening":
            continue
        if len(answers_across_states(skill, scene, question, d.id)) == 1:
            irrel.append(d.id)
    _ = Persona
    return irrel
