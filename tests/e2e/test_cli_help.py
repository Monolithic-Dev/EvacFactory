from typer.testing import CliRunner

from evacfactory.cli import app

COMMANDS = [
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
]


def test_help_lists_ten_commands() -> None:
    runner = CliRunner()
    res = runner.invoke(app, ["--help"])
    assert res.exit_code == 0
    for cmd in COMMANDS:
        assert cmd in res.output


def test_each_subcommand_help() -> None:
    runner = CliRunner()
    for cmd in COMMANDS:
        res = runner.invoke(app, [cmd, "--help"])
        assert res.exit_code == 0, f"{cmd} --help failed: {res.output}"
