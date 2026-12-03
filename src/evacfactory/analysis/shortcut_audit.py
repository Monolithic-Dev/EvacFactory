"""Shortcut audit runner writing baselines/B05..B07.json and reports/shortcut_audit.md."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from evacfactory.core.io import ensure_dir
from evacfactory.verify.baselines.learned import train_and_eval


@dataclass
class ShortcutReport:
    results: dict[str, dict[str, Any]]
    any_leak: bool
    report_path: Path


def run_shortcut_audit(
    train_build: Path,
    test_build: Path,
    out_dir: Path = Path("reports"),
) -> ShortcutReport:
    """Run B05/B06/B07 learned baselines and write JSON + markdown report."""
    res = train_and_eval(train_build, test_build)
    b_dir = ensure_dir(test_build / "baselines")
    for name, data in res.items():
        (b_dir / f"{name}.json").write_text(
            json.dumps(data, indent=2, sort_keys=True), encoding="utf-8"
        )

    lines = [
        "# Shortcut Audit Report",
        "",
        "| Baseline | n | Overall Acc | Any Leak? |",
        "|---|---:|---:|---|",
    ]
    any_leak = False
    for name, data in sorted(res.items()):
        any_leak = any_leak or bool(data["any_leak"])
        lines.append(f"| {name} | {data['n']} | {data['overall']:.1%} | {data['any_leak']} |")

    ensure_dir(out_dir)
    md_path = out_dir / "shortcut_audit.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return ShortcutReport(results=res, any_leak=any_leak, report_path=md_path)
