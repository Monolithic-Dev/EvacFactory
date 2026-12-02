"""Controlled room label assignment (docs/generator-spec.md §6)."""

from __future__ import annotations

from typing import Any

from evacfactory.core.schemas import Room, RoomKind


def assign_labels(rooms: list[Room], rng: Any) -> None:
    """Assign unique labels from the controlled vocabulary in-place."""
    corridor_idx = 1
    counts: dict[str, int] = {
        "Room": 0,
        "Office": 0,
        "Store": 0,
        "Toilet": 0,
    }
    singletons_used: set[str] = set()
    room_prefixes = ["Room", "Room", "Office", "Office", "Store", "Toilet", "Kitchen", "Plant Room"]

    for r in sorted(rooms, key=lambda x: x.id):
        if r.kind == RoomKind.CORRIDOR:
            r.label = f"Corridor C{corridor_idx}"
            corridor_idx += 1
        elif r.kind == RoomKind.STAIR:
            if "Stairs" not in singletons_used:
                r.label = "Stairs"
                singletons_used.add("Stairs")
            else:
                n = sum(1 for s in singletons_used if s.startswith("Stairs")) + 1
                lbl = f"Stairs {n}"
                singletons_used.add(lbl)
                r.label = lbl
        elif r.kind == RoomKind.LIFT:
            if "Lift" not in singletons_used:
                r.label = "Lift"
                singletons_used.add("Lift")
            else:
                n = sum(1 for s in singletons_used if s.startswith("Lift")) + 1
                lbl = f"Lift {n}"
                singletons_used.add(lbl)
                r.label = lbl
        elif r.kind == RoomKind.LOBBY:
            if "Lobby" not in singletons_used:
                r.label = "Lobby"
                singletons_used.add("Lobby")
            else:
                n = sum(1 for s in singletons_used if s.startswith("Lobby")) + 1
                lbl = f"Lobby {n}"
                singletons_used.add(lbl)
                r.label = lbl
        else:
            prefix = room_prefixes[int(rng.integers(0, len(room_prefixes)))]
            if prefix in ("Kitchen", "Plant Room"):
                if prefix not in singletons_used:
                    singletons_used.add(prefix)
                    r.label = prefix
                else:
                    counts["Room"] += 1
                    r.label = f"Room {counts['Room']}"
            else:
                counts[prefix] += 1
                r.label = f"{prefix} {counts[prefix]}"
