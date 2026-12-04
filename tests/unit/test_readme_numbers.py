"""Verify README.md card summary block matches validity_card.json."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.render_readme_numbers import render_block


def test_readme_numbers_match_card_json() -> None:
    card = json.loads(Path("validity_card.json").read_text(encoding="utf-8"))
    expected_block = render_block(card)
    readme = Path("README.md").read_text(encoding="utf-8")
    assert expected_block in readme
