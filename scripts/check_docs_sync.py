"""Verify docs, constants, enums, CLI commands, and OpenAPI routes are in sync."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from evacfactory.api.main import create_app
from evacfactory.cli import app as cli_app
from evacfactory.core import constants, version
from evacfactory.core.schemas import Band, Persona, SkillId, Style, Variant


def check_all() -> list[str]:
    errors: list[str] = []

    # 1. Key constants in core/constants.py & core/version.py
    for name in ("CELL_M", "AUDIT_N", "VIS_MIN", "ID_REGEX"):
        if not hasattr(constants, name):
            errors.append(f"Missing constant in core.constants: {name}")
    if not hasattr(version, "SCHEMA_VERSION"):
        errors.append("Missing constant in core.version: SCHEMA_VERSION")

    # 2. Core enums
    if len(list(SkillId)) < 12:
        errors.append(f"Expected >= 12 SkillId members, found {len(list(SkillId))}")
    for enum_cls in (Variant, Persona, Band, Style):
        if len(list(enum_cls)) == 0:
            errors.append(f"Empty enum: {enum_cls.__name__}")

    # 3. CLI commands documented in docs/api-spec.md §3
    registered_cmds = {c.name for c in cli_app.registered_commands if c.name}
    expected_cmds = {
        "build",
        "verify",
        "eval",
        "probe",
        "analyze",
        "card",
        "audit-sample",
        "audit-score",
        "export-replay",
        "serve",
    }
    missing_cmds = sorted(expected_cmds - registered_cmds)
    if missing_cmds:
        errors.append(f"Missing CLI commands: {missing_cmds}")

    # 4. OpenAPI paths cover docs/api-spec.md §2
    app = create_app(build_dir=Path("data/samples"), mode="replay")
    paths = app.openapi().get("paths", {})
    expected_routes = [
        ("/api/v1/health", "get"),
        ("/api/v1/models", "get"),
        ("/api/v1/scenes", "post"),
        ("/api/v1/scenes/{scene_id}", "get"),
        ("/api/v1/scenes/{scene_id}/render-meta", "get"),
        ("/api/v1/images/{image_sha256}.png", "get"),
        ("/api/v1/items/{item_id}", "get"),
        ("/api/v1/items/{item_id}/overlay", "get"),
        ("/api/v1/items/{item_id}/proof", "get"),
        ("/api/v1/items/{item_id}/ask", "post"),
        ("/api/v1/items/{item_id}/score", "post"),
        ("/api/v1/edits", "post"),
        ("/api/v1/results/summary", "get"),
        ("/api/v1/validity-card", "get"),
    ]
    for path, method in expected_routes:
        if path not in paths or method not in paths[path]:
            errors.append(f"Missing OpenAPI route: {method.upper()} {path}")

    # 5. No TODO or TBD in README.md, LIMITATIONS.md, or top-level docs/*.md
    todo_re = re.compile(r"\b(TODO|TBD)\b")
    for fp in [Path("README.md"), Path("LIMITATIONS.md"), *sorted(Path("docs").glob("*.md"))]:
        if fp.is_file():
            txt = fp.read_text(encoding="utf-8")
            if todo_re.search(txt):
                errors.append(f"Found TODO/TBD in {fp}")

    return errors


def main() -> int:
    errs = check_all()
    if errs:
        for e in errs:
            print(f"[docs-sync FAIL] {e}")
        return 1
    print("[docs-sync OK] All constants, enums, CLI commands, OpenAPI routes, and docs verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
