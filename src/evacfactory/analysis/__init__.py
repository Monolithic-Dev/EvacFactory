"""Analysis pipeline entrypoint (`evacfactory analyze`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from evacfactory.analysis.duck import build_duckdb
from evacfactory.analysis.figures import generate_figures
from evacfactory.analysis.tables import generate_tables
from evacfactory.core.io import ensure_dir


def run_all(
    runs: list[Path],
    plan: Path = Path("ANALYSIS_PLAN.md"),
    out: Path = Path("reports"),
    *,
    build_dir: Path | None = None,
    audit_dir: Path | None = None,
) -> dict[str, Any]:
    """Run DuckDB assembly, tables T1-T6, and figures F1-F10."""
    _ = plan
    ensure_dir(out)
    resolved_build = build_dir or Path("data/samples")
    db_path = build_duckdb(resolved_build, runs, out=out / "analysis.duckdb")
    tables = generate_tables(db_path, resolved_build, out_dir=out / "tables")
    figs = generate_figures(db_path, resolved_build, out_dir=out / "figures", audit_dir=audit_dir)
    return {"db_path": db_path, "tables": list(tables.keys()), "figures": [f.name for f in figs]}
