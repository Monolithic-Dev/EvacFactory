"""Phase 11 tests verifying docs, constants, CLI commands, and OpenAPI stay in sync."""

from __future__ import annotations

import re
from pathlib import Path

from evacfactory.api.main import create_app
from evacfactory.cli import app as cli_app
from evacfactory.core import constants, version


def test_constants_in_docs_match_code() -> None:
    doc = Path("docs/project-structure.md").read_text(encoding="utf-8")
    assert str(constants.CELL_M) in doc
    assert version.SCHEMA_VERSION in doc
    assert str(constants.AUDIT_N) in doc


def test_cli_commands_documented() -> None:
    registered = {c.name for c in cli_app.registered_commands if c.name}
    expected = {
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
    assert expected.issubset(registered)


def test_openapi_covers_api_spec() -> None:
    app = create_app(build_dir=Path("data/samples"), mode="replay")
    paths = app.openapi()["paths"]
    for route in (
        "/api/v1/health",
        "/api/v1/models",
        "/api/v1/scenes",
        "/api/v1/items/{item_id}",
        "/api/v1/items/{item_id}/proof",
        "/api/v1/items/{item_id}/ask",
        "/api/v1/edits",
        "/api/v1/results/summary",
        "/api/v1/validity-card",
    ):
        assert route in paths


def test_no_todo_in_docs() -> None:
    todo_re = re.compile(r"\b(TODO|TBD)\b")
    for fp in [Path("README.md"), Path("LIMITATIONS.md"), *sorted(Path("docs").glob("*.md"))]:
        assert not todo_re.search(fp.read_text(encoding="utf-8")), f"Found TODO/TBD in {fp}"
