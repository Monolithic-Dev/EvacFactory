"""Generate THIRD_PARTY.md from uv.lock and asset/system licences."""

from __future__ import annotations

import re
from pathlib import Path


def parse_uv_lock(lock_path: Path) -> list[tuple[str, str]]:
    if not lock_path.is_file():
        return []
    pkgs: list[tuple[str, str]] = []
    name = ""
    version = ""
    for line in lock_path.read_text(encoding="utf-8").splitlines():
        if line.strip() == "[[package]]":
            if name:
                pkgs.append((name, version))
            name = ""
            version = ""
        elif line.startswith("name = "):
            name = line.split("=", 1)[1].strip().strip('"')
        elif line.startswith("version = "):
            version = line.split("=", 1)[1].strip().strip('"')
    if name:
        pkgs.append((name, version))
    return sorted(set(pkgs))


def main() -> None:
    pkgs = parse_uv_lock(Path("uv.lock"))
    lines = [
        "# Third-Party Notices & Licences",
        "",
        "## Fonts & System Tools",
        "- **Noto Sans (`assets/fonts/NotoSans-*.ttf`):** SIL Open Font License 1.1 (OFL-1.1)",
        "- **Tesseract OCR:** Apache License 2.0",
        "",
        f"## Python Dependencies (`uv.lock`, {len(pkgs)} packages)",
        "",
        "| Package | Version |",
        "|---|---|",
    ]
    for n, v in pkgs:
        if re.match(r"^[A-Za-z0-9_.-]+$", n):
            lines.append(f"| `{n}` | `{v}` |")
    Path("THIRD_PARTY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote THIRD_PARTY.md ({len(pkgs)} packages)")


if __name__ == "__main__":
    main()
