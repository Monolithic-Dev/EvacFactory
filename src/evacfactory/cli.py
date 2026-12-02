"""EvacFactory Typer CLI (docs/api-spec.md §3)."""

from pathlib import Path
from typing import NoReturn

import typer

from evacfactory.core.constants import EXIT_GATE_FAIL

app = typer.Typer(
    name="evacfactory",
    no_args_is_help=True,
    help="EvacFactory: seeded visual task factory and multimodal evaluation suite.",
)


def _not_implemented(cmd: str) -> NoReturn:
    typer.echo(f"{cmd}: not implemented yet")
    raise typer.Exit(code=EXIT_GATE_FAIL)


@app.command("build")
def build_cmd(
    family: str = typer.Option("evac", "--family", help="Plugin family name."),
    seed: int = typer.Option(7, "--seed", help="Base seed."),
    n: int = typer.Option(400, "--n", help="Number of scenes to generate."),
    tier: int = typer.Option(1, "--tier", help="Maximum tier (0, 1, or 2)."),
    out: Path = typer.Option(Path("data/builds/b0007-t1"), "--out", help="Output build directory."),
    workers: int = typer.Option(8, "--workers", help="Worker count."),
    skills: str | None = typer.Option(None, "--skills", help="Comma-separated skill IDs."),
    no_twins: bool = typer.Option(False, "--no-twins", help="Skip twin variant generation."),
    config: Path = typer.Option(
        Path("configs/knobs.default.yaml"), "--config", help="Knobs config YAML."
    ),
) -> None:
    """Generate scenes, questions, twins, render, run gates, and write build dir."""
    _not_implemented("build")


@app.command("verify")
def verify_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory to verify."),
    sample: int | None = typer.Option(None, "--sample", help="Sample size for G04/G05."),
    strict: bool = typer.Option(False, "--strict", help="Run all gates on all items."),
) -> None:
    """Offline re-verification of a build."""
    _not_implemented("verify")


@app.command("eval")
def eval_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    models: str = typer.Option(..., "--models", help="Comma-separated model IDs."),
    sample: int = typer.Option(1500, "--sample", help="Stratified item sample size."),
    prompt: str = typer.Option("p1", "--prompt", help="Prompt variant (p1|p2|p3)."),
    run_id: str = typer.Option("r001", "--run-id", help="Run identifier."),
    max_usd: float = typer.Option(100.0, "--max-usd", help="Budget cap in USD."),
    resume: bool = typer.Option(False, "--resume", help="Resume an existing run."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print cost estimate and exit."),
) -> None:
    """Run models on items."""
    _not_implemented("eval")


@app.command("probe")
def probe_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    models: str = typer.Option(..., "--models", help="Comma-separated model IDs."),
    sample: int = typer.Option(300, "--sample", help="Sample size for probe."),
    run_id: str = typer.Option("r001p", "--run-id", help="Probe run identifier."),
) -> None:
    """Graph-extraction probe."""
    _not_implemented("probe")


@app.command("analyze")
def analyze_cmd(
    runs: str = typer.Option(..., "--runs", help="Comma-separated run directories."),
    plan: Path = typer.Option(Path("ANALYSIS_PLAN.md"), "--plan", help="Analysis plan path."),
    out: Path = typer.Option(Path("reports/"), "--out", help="Output reports directory."),
) -> None:
    """Generate tables and figures per ANALYSIS_PLAN.md."""
    _not_implemented("analyze")


@app.command("card")
def card_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    runs: str = typer.Option(..., "--runs", help="Comma-separated run directories."),
    out: Path = typer.Option(Path("VALIDITY_CARD.md"), "--out", help="Output Validity Card path."),
) -> None:
    """Write the Validity Card."""
    _not_implemented("card")


@app.command("audit-sample")
def audit_sample_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    n: int = typer.Option(120, "--n", help="Stratified audit sample size."),
    seed: int = typer.Option(99, "--seed", help="Audit sampling seed."),
    out: Path = typer.Option(Path("audit/"), "--out", help="Output audit directory."),
) -> None:
    """Draw the stratified human audit sample."""
    _not_implemented("audit-sample")


@app.command("audit-score")
def audit_score_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    audit: Path = typer.Option(Path("audit/"), "--audit", help="Audit directory."),
) -> None:
    """Score the human audit and compute the defect bound."""
    _not_implemented("audit-score")


@app.command("export-replay")
def export_replay_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    runs: str = typer.Option(..., "--runs", help="Comma-separated run directories."),
    out: Path = typer.Option(Path("demo/replay/"), "--out", help="Output replay bundle dir."),
) -> None:
    """Export static bundle for offline demo."""
    _not_implemented("export-replay")


@app.command("serve")
def serve_cmd(
    build: Path = typer.Option(Path("data/samples"), "--build", help="Build directory."),
    mode: str = typer.Option("replay", "--mode", help="API mode (live|replay)."),
    port: int = typer.Option(8000, "--port", help="HTTP port."),
) -> None:
    """Run the FastAPI server (and static web if built)."""
    _not_implemented("serve")


if __name__ == "__main__":
    app()
