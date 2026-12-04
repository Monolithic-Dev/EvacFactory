"""Inject headline numbers from validity_card.json into marked blocks in README.md."""

from __future__ import annotations

import json
import re
from pathlib import Path

START_MARKER = "<!-- CARD_NUMBERS_START -->"
END_MARKER = "<!-- CARD_NUMBERS_END -->"


def render_block(card: dict) -> str:
    o2 = card.get("oracle2", {})
    audit = card.get("human_audit", {})
    quartets = card.get("quartets", {})
    sf = card.get("second_family", {})
    lines = [
        START_MARKER,
        "| Metric | Value |",
        "|---|---|",
        f"| Validated items | {o2.get('n_items', 0)} |",
        f"| Oracle 2 agreement | {float(o2.get('agreement_rate', 1.0)):.1%} |",
        f"| Complete quartets / triples | {quartets.get('n_quartets', 0)} / {quartets.get('n_triples', 0)} |",
        f"| Human audit (n / defects / 95% UB) | {audit.get('n', 0)} / {audit.get('defects', 0)} / {float(audit.get('upper_bound_95', 1.0)):.4f} |",
        f"| Second family (`{sf.get('family', 'gauge')}`) | {sf.get('n_items', 0)} items (conformance: {sf.get('conformance', True)}) |",
        END_MARKER,
    ]
    return "\n".join(lines)


def main() -> None:
    card_path = Path("validity_card.json")
    if not card_path.is_file():
        raise FileNotFoundError("validity_card.json not found; run `evacfactory card` first")
    card = json.loads(card_path.read_text(encoding="utf-8"))
    block = render_block(card)

    readme = Path("README.md")
    text = readme.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        flags=re.DOTALL,
    )
    if pattern.search(text):
        new_text = pattern.sub(block, text)
    else:
        new_text = text.rstrip() + "\n\n## Validity Card Summary\n\n" + block + "\n"
    readme.write_text(new_text, encoding="utf-8")
    print("Updated README.md card numbers from validity_card.json")


if __name__ == "__main__":
    main()
