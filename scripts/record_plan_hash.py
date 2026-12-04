"""Record the ANALYSIS_PLAN.md git commit hash into README.md under Pre-registration."""

from __future__ import annotations

import subprocess
from pathlib import Path


def main() -> None:
    plan_hash = subprocess.check_output(
        ["git", "log", "-n", "1", "--format=%H", "--", "ANALYSIS_PLAN.md"],
        text=True,
    ).strip()
    if not plan_hash:
        plan_hash = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()

    readme = Path("README.md")
    text = readme.read_text(encoding="utf-8") if readme.is_file() else "# EvacFactory\n"
    marker = "## Pre-registration"
    line = f"- `ANALYSIS_PLAN.md` commit: `{plan_hash}`\n"
    if marker in text:
        before, after = text.split(marker, 1)
        lines = after.splitlines(keepends=True)
        filtered = [ln for ln in lines if "ANALYSIS_PLAN.md" not in ln]
        new_text = before + marker + "\n\n" + line + "".join(filtered).lstrip("\n")
    else:
        new_text = text.rstrip() + f"\n\n{marker}\n\n{line}"
    readme.write_text(new_text, encoding="utf-8")
    print(f"Recorded ANALYSIS_PLAN.md hash: {plan_hash}")


if __name__ == "__main__":
    main()
