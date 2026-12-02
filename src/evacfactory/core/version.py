"""Package and schema version helpers."""

import subprocess
from typing import Literal

__version__ = "0.1.0"
SCHEMA_VERSION: Literal["1.0"] = "1.0"
SCHEMA_STATUS = "v0.9-draft"


def git_short_hash() -> str:
    """Return the current git short commit hash, or 'nogit' if unavailable."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        )
        return out.strip() or "nogit"
    except Exception:
        return "nogit"
