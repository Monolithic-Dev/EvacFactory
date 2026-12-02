"""Paraphrase templates for Tier-0 skills (never name internal IDs)."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import SkillId

BANK: dict[SkillId, list[str]] = {
    SkillId.SK01_REACHABILITY: [
        "Starting at 'You are here', can a person reach at least one exit?",
        "From the 'You are here' marker, is there any usable evacuation route to an exit?",
        "Can someone at 'You are here' safely walk to at least one exit?",
        "Is at least one exit reachable from 'You are here'?",
    ],
    SkillId.SK02_NEAREST_EXIT: [
        "Which exit is the shortest walk from 'You are here'?",
        "From 'You are here', which usable exit has the shortest walking route?",
        "Which exit should a person at 'You are here' take to minimise walking distance?",
        "Starting at 'You are here', which reachable exit is closest by walking path?",
    ],
    SkillId.SK04_CUTOFF_SET: [
        "List every room (not marked with fire) from which no exit can be reached.",
        "Which non-fire rooms are completely cut off from all exits?",
        "Name all rooms without fire from which no usable path leads to any exit.",
        "List all rooms (excluding rooms with fire) that cannot reach any exit.",
    ],
    SkillId.SK06_PERSONA_ROUTE: [
        "A wheelchair user is at 'You are here'. They cannot use stairs or exits marked Steps. Which exit should they use?",
        "Starting at 'You are here', which exit is the shortest usable route for a wheelchair user (no stairs, no Steps exits)?",
        "A person using a wheelchair is at 'You are here' and must avoid stairs and Steps exits. Which exit is closest by usable path?",
        "For a wheelchair user at 'You are here' (cannot use stairs or Steps exits), which exit has the shortest route?",
    ],
    SkillId.SK07_HAZARD_ROUTE: [
        "Fire is marked on the plan. Which exit is the shortest walk from 'You are here' that avoids fire?",
        "Avoiding all rooms marked with fire, which exit is the shortest walk from 'You are here'?",
        "From 'You are here', which usable exit is closest without entering any fire-marked room?",
        "Given the fire hazard shown, which exit provides the shortest safe walking route from 'You are here'?",
    ],
}


def render_question(skill_id: SkillId, params: dict[str, Any], rng: Any) -> str:
    """Pick a deterministic paraphrase template for `skill_id` and format with `params`."""
    forms = BANK[skill_id]
    tmpl = forms[int(rng.integers(0, len(forms)))]
    return tmpl.format(**params) if params else tmpl
