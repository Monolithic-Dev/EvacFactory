"""Security check: ensure no .env or API key patterns are tracked in git."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

KEY_RE = re.compile(r"(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z\-_]{30,})")


def test_no_env_file_and_no_key_patterns() -> None:
    tracked = subprocess.check_output(["git", "ls-files"], text=True).splitlines()
    assert ".env" not in tracked
    for rel in tracked:
        if rel.startswith("docs/") or rel.endswith(".png"):
            continue
        fp = Path(rel)
        if not fp.is_file():
            continue
        txt = fp.read_text(encoding="utf-8", errors="ignore")
        assert not KEY_RE.search(txt), f"Potential secret key pattern found in {rel}"
