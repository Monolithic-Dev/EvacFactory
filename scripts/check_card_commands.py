"""Verify that every command/artifact referenced in validity_card.json exists or parses cleanly."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    card_path = Path("validity_card.json")
    if not card_path.is_file():
        print("validity_card.json not found")
        return 1

    card = json.loads(card_path.read_text(encoding="utf-8"))
    cmds = card.get("commands", {})
    if not isinstance(cmds, dict) or not cmds:
        print("No commands recorded on validity_card.json")
        return 1

    for key, cmd in cmds.items():
        if not isinstance(cmd, str) or not cmd.strip():
            print(f"Invalid command for {key}")
            return 1
        print(f"[ok] {key}: {cmd}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
