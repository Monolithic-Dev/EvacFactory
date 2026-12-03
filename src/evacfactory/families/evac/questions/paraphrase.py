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
    SkillId.SK03_DISTANCE: [
        "How long, in metres, is the shortest usable route from 'You are here' to Exit {exit}?",
        "What is the shortest walking distance in metres from 'You are here' to Exit {exit}?",
        "Using the scale bar, how many metres is the shortest usable path from 'You are here' to Exit {exit}?",
    ],
    SkillId.SK05_BOTTLENECK: [
        "Which single open door, if it also became blocked, would leave the most rooms unable to reach any exit?",
        "If one currently open interior door were blocked, which door would cut off the largest number of rooms from all exits?",
        "Which open interior door is the worst single-door bottleneck (cutting off the most rooms if blocked)?",
    ],
    SkillId.SK08_ORIENTATION: [
        "Which exit is on the {direction} side of the building?",
        "According to the north arrow, which exit lies on the {direction} perimeter?",
        "Which exit is located on the {direction} side of the floor plan?",
    ],
    SkillId.SK09_LEGEND_COUNT: [
        "How many fire extinguishers are shown on this floor?",
        "Count the total number of fire extinguisher markers depicted on the plan.",
        "How many fire extinguisher symbols appear on this floor plan?",
    ],
    SkillId.SK10_COUNTERFACTUAL: [
        "Suppose {room} also becomes unusable because of fire. Which exit is then the shortest walk from 'You are here'?",
        "If {room} were blocked by fire, which usable exit would be the shortest walk from 'You are here'?",
        "Assuming {room} cannot be entered due to fire, which exit has the shortest route from 'You are here'?",
    ],
    SkillId.SK11_SECOND_NEAREST: [
        "Which exit is the second-nearest by walking from 'You are here'?",
        "After the closest exit, which usable exit has the second-shortest walking route from 'You are here'?",
        "Which reachable exit is the second-closest by walking distance from 'You are here'?",
    ],
    SkillId.SK12_ROUTE_VERIFY: [
        "List, in order, the rooms a person should pass through from 'You are here' to Exit {exit} by the shortest usable route. Start with the room containing 'You are here' and end with 'Exit {exit}'.",
        "Give the ordered list of room labels from 'You are here' to Exit {exit} along the shortest usable path, ending with 'Exit {exit}'.",
        "What is the shortest usable room-by-room route from 'You are here' to Exit {exit}? Start with the start room and end with 'Exit {exit}'.",
    ],
}


def render_question(skill_id: SkillId, params: dict[str, Any], rng: Any) -> str:
    """Pick a deterministic paraphrase template for `skill_id` and format with `params`."""
    forms = BANK[skill_id]
    tmpl = forms[int(rng.integers(0, len(forms)))]
    return tmpl.format(**params) if params else tmpl
