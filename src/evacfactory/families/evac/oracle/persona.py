"""Persona routing rules for Oracle 1."""

from __future__ import annotations

from dataclasses import dataclass

from evacfactory.core.schemas import Door, Persona, Room, RoomKind


@dataclass(frozen=True)
class PersonaRules:
    allow_stairs: bool
    allow_steps_exit: bool


def rules_for(persona: Persona) -> PersonaRules:
    """Return routing rules for `persona`."""
    if persona == Persona.WHEELCHAIR:
        return PersonaRules(allow_stairs=False, allow_steps_exit=False)
    return PersonaRules(allow_stairs=True, allow_steps_exit=True)


def room_allowed(room: Room, rules: PersonaRules, hazard_override: str | None = None) -> bool:
    """Return True iff `room` is traversable under `rules`."""
    hazard = (
        room.hazard
        if hazard_override is None
        else (None if hazard_override == "none" else hazard_override)
    )
    if hazard is not None:
        return False
    if room.kind == RoomKind.LIFT:
        return False
    return not (room.kind == RoomKind.STAIR and not rules.allow_stairs)


def exit_allowed(
    door: Door,
    rules: PersonaRules,
    *,
    blocked_override: bool | None = None,
    step_free_override: bool | None = None,
) -> bool:
    """Return True iff exit `door` is usable under `rules`."""
    blocked = door.blocked if blocked_override is None else blocked_override
    if blocked:
        return False
    step_free = door.step_free if step_free_override is None else step_free_override
    return not (not step_free and not rules.allow_steps_exit)
