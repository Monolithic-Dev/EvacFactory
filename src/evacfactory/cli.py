"""EvacFactory Typer CLI (docs/api-spec.md §3)."""

from pathlib import Path
from typing import Any, Literal, NoReturn, cast

import typer

from evacfactory.core.constants import (
    EXIT_BAD_ARGS,
    EXIT_BUDGET,
    EXIT_GATE_FAIL,
    EXIT_NO_CREDS,
    EXIT_OK,
)
from evacfactory.core.schemas import SkillId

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
    workers: int = typer.Option(0, "--workers", help="Worker count (0 = auto)."),
    skills: str | None = typer.Option(None, "--skills", help="Comma-separated skill IDs."),
    no_twins: bool = typer.Option(False, "--no-twins", help="Skip twin variant generation."),
    no_verify: bool = typer.Option(False, "--no-verify", help="Skip verification gates."),
    config: Path = typer.Option(
        Path("configs/knobs.default.yaml"), "--config", help="Knobs config YAML."
    ),
) -> None:
    """Generate scenes, questions, twins, render, run gates, and write build dir."""
    from evacfactory.pipeline import build

    _ = config
    skill_list: list[Any] | None = None
    if skills:
        if family == "evac":
            try:
                skill_list = [SkillId(s.strip()) for s in skills.split(",") if s.strip()]
            except ValueError as exc:
                typer.echo(f"Invalid skill id: {exc}")
                raise typer.Exit(code=EXIT_BAD_ARGS) from exc
        else:
            skill_list = [s.strip() for s in skills.split(",") if s.strip()]

    rep = build(
        family=family,
        base_seed=seed,
        n=n,
        tier=tier,
        out_dir=out,
        workers=workers,
        skills=skill_list,
        no_twins=no_twins,
        no_verify=no_verify,
    )
    typer.echo(
        f"{rep.build_id}: {rep.n_scenes} scenes -> {rep.n_items} items (final) | "
        f"rejections={rep.n_rejections} | {rep.wall_s:.2f}s"
    )
    raise typer.Exit(code=EXIT_OK)


@app.command("verify")
def verify_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory to verify."),
    sample: int = typer.Option(0, "--sample", help="Sample size for G04/G05."),
    strict: bool = typer.Option(False, "--strict", help="Run all gates on all items."),
) -> None:
    """Offline re-verification of a build."""
    from evacfactory.pipeline import verify_build

    rep = verify_build(build, sample=sample, strict=strict)
    if not rep.passed:
        typer.echo(
            f"verify FAILED: manifest_errors={rep.manifest_errors} "
            f"gate_failures={rep.gate_failures[:5]} oracle_disagreements={rep.oracle_disagreements[:5]}"
        )
        raise typer.Exit(code=EXIT_GATE_FAIL)
    typer.echo(f"verify PASSED: {build}")
    raise typer.Exit(code=EXIT_OK)


@app.command("eval")
def eval_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    models: str = typer.Option(..., "--models", help="Comma-separated model IDs."),
    sample: int = typer.Option(1500, "--sample", help="Maximum items, sampled in whole groups."),
    prompt: str = typer.Option("p1", "--prompt", help="Prompt variant (p1|p2|p3)."),
    run_id: str = typer.Option("r001", "--run-id", help="Run identifier."),
    max_usd: float = typer.Option(100.0, "--max-usd", help="Budget cap in USD."),
    resume: bool = typer.Option(False, "--resume", help="Resume an existing run."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print cost estimate and exit."),
) -> None:
    """Run models on items."""
    import asyncio

    from evacfactory.harness.adapters.registry import MissingCredentials
    from evacfactory.harness.budget import BudgetExceeded
    from evacfactory.harness.runner import run_eval

    if prompt not in ("p1", "p2", "p3"):
        typer.echo(f"Invalid prompt variant: {prompt}")
        raise typer.Exit(code=EXIT_BAD_ARGS)

    model_list = [m.strip() for m in models.split(",") if m.strip()]
    try:
        summary = asyncio.run(
            run_eval(
                build,
                model_list,
                sample=sample,
                prompt=cast(Literal["p1", "p2", "p3"], prompt),
                run_id=run_id,
                max_usd=max_usd,
                resume=resume,
                dry_run=dry_run,
            )
        )
    except MissingCredentials as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=EXIT_NO_CREDS) from exc
    except BudgetExceeded as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=EXIT_BUDGET) from exc
    except ValueError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=EXIT_BAD_ARGS) from exc

    if dry_run:
        typer.echo(f"dry-run estimate: {summary.estimates}")
    else:
        typer.echo(
            f"eval complete: run_id={summary.run_id} calls={summary.calls} "
            f"cache_hits={summary.cache_hits} format_failures={summary.format_failures} "
            f"errors={summary.errors} usd={summary.spent_usd}"
        )
    raise typer.Exit(code=EXIT_OK)


@app.command("probe")
def probe_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    models: str = typer.Option(..., "--models", help="Comma-separated model IDs."),
    sample: int = typer.Option(300, "--sample", help="Sample size for probe."),
    run_id: str = typer.Option("r001p", "--run-id", help="Probe run identifier."),
) -> None:
    """Graph-extraction probe."""
    import asyncio

    from evacfactory.harness.adapters.registry import MissingCredentials
    from evacfactory.harness.probes import run_probe

    model_list = [m.strip() for m in models.split(",") if m.strip()]
    try:
        results = asyncio.run(run_probe(build, model_list, sample=sample, run_id=run_id))
    except MissingCredentials as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=EXIT_NO_CREDS) from exc
    typer.echo(f"probe complete: run_id={run_id} n={len(results)}")
    raise typer.Exit(code=EXIT_OK)


@app.command("analyze")
def analyze_cmd(
    runs: str = typer.Option(..., "--runs", help="Comma-separated run directories."),
    plan: Path = typer.Option(Path("ANALYSIS_PLAN.md"), "--plan", help="Analysis plan path."),
    out: Path = typer.Option(Path("reports/"), "--out", help="Output reports directory."),
    build: Path = typer.Option(Path("data/samples"), "--build", help="Build directory."),
    audit: Path | None = typer.Option(None, "--audit", help="Optional audit directory."),
) -> None:
    """Generate tables and figures per ANALYSIS_PLAN.md."""
    from evacfactory.analysis import run_all

    run_dirs = [Path(r.strip()) for r in runs.split(",") if r.strip()]
    res = run_all(run_dirs, plan=plan, out=out, build_dir=build, audit_dir=audit)
    typer.echo(
        f"analyze complete: tables={len(res['tables'])} figures={len(res['figures'])} -> {out}"
    )
    raise typer.Exit(code=EXIT_OK)


@app.command("card")
def card_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    runs: str = typer.Option(..., "--runs", help="Comma-separated run directories."),
    out: Path = typer.Option(Path("VALIDITY_CARD.md"), "--out", help="Output Validity Card path."),
    reports: Path = typer.Option(
        Path("reports"), "--reports", help="Output directory for API reports."
    ),
    audit: Path | None = typer.Option(None, "--audit", help="Optional audit directory."),
) -> None:
    """Write the Validity Card."""
    from evacfactory.analysis.card import build_card

    run_dirs = [Path(r.strip()) for r in runs.split(",") if r.strip()]
    art = build_card(
        build,
        run_dirs,
        audit_dir=audit,
        out_md=out,
        out_json=out.with_name("validity_card.json"),
        reports_dir=reports,
    )
    typer.echo(f"card complete: {art.md_path} + {art.json_path}")
    raise typer.Exit(code=EXIT_OK)


@app.command("audit-sample")
def audit_sample_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    n: int = typer.Option(120, "--n", help="Stratified audit sample size."),
    seed: int = typer.Option(99, "--seed", help="Audit sampling seed."),
    out: Path = typer.Option(Path("audit/"), "--out", help="Output audit directory."),
) -> None:
    """Draw the stratified human audit sample."""
    from evacfactory.verify.audit.sample import draw_sample

    res = draw_sample(build, n=n, seed=seed, out_dir=out)
    typer.echo(
        f"audit-sample complete: n={len(res.item_ids)} commit={res.frozen_commit} -> {res.out_dir}"
    )
    raise typer.Exit(code=EXIT_OK)


@app.command("audit-score")
def audit_score_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    audit: Path = typer.Option(Path("audit/"), "--audit", help="Audit directory."),
) -> None:
    """Score the human audit and compute the defect bound."""
    from evacfactory.verify.audit.score import score_audit

    res = score_audit(audit, build_dir=build)
    typer.echo(
        f"audit-score complete: n={res.n} defects={res.defects} "
        f"upper_bound_95={res.upper_bound_95:.4f} kappa={res.fleiss_kappa:.3f}"
    )
    raise typer.Exit(code=EXIT_OK)


@app.command("export-replay")
def export_replay_cmd(
    build: Path = typer.Option(..., "--build", help="Build directory."),
    runs: str = typer.Option("", "--runs", help="Comma-separated run directories."),
    out: Path = typer.Option(Path("demo/replay/"), "--out", help="Output replay bundle dir."),
    max_items: int = typer.Option(400, "--max-items", help="Maximum items in bundle."),
) -> None:
    """Export static bundle for offline demo."""
    from evacfactory.api.replay_export import export_replay

    run_dirs = [Path(r.strip()) for r in runs.split(",") if r.strip()]
    rep = export_replay(build, run_dirs, out, max_items=max_items)
    typer.echo(
        f"export-replay complete: {rep.n_items} items ({rep.n_groups} groups, "
        f"{rep.total_bytes / (1024 * 1024):.2f} MB) -> {rep.out_dir}"
    )
    raise typer.Exit(code=EXIT_OK)


@app.command("serve")
def serve_cmd(
    build: Path = typer.Option(Path("data/samples"), "--build", help="Build directory."),
    mode: str = typer.Option("replay", "--mode", help="API mode (live|replay)."),
    port: int = typer.Option(8000, "--port", help="HTTP port."),
    host: str = typer.Option("0.0.0.0", "--host", help="Bind host."),
    runs: Path | None = typer.Option(None, "--runs", help="Replay run directory."),
    reports: Path | None = typer.Option(
        None, "--reports", help="Matching results and card directory."
    ),
) -> None:
    """Run the FastAPI server (and static web if built)."""
    import uvicorn

    from evacfactory.api.main import create_app

    if mode not in ("live", "replay"):
        typer.echo(f"Invalid mode: {mode}")
        raise typer.Exit(code=EXIT_BAD_ARGS)
    app_inst = create_app(
        build_dir=build,
        mode=cast(Literal["live", "replay"], mode),
        runs_dir=runs,
        reports_dir=reports,
    )
    uvicorn.run(app_inst, host=host, port=port)
    raise typer.Exit(code=EXIT_OK)


if __name__ == "__main__":
    app()
