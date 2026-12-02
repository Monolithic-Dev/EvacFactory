import subprocess
import sys
import tomllib
from pathlib import Path


def test_oracle2_independence_contract_present() -> None:
    pyproject = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    contracts = pyproject["tool"]["importlinter"]["contracts"]
    names = [c["name"] for c in contracts]
    assert "oracle2-independence" in names

    res = subprocess.run(
        [sys.executable, "-m", "importlinter.cli", "lint-imports"],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        res = subprocess.run(
            ["lint-imports"],
            capture_output=True,
            text=True,
        )
    assert res.returncode == 0, f"lint-imports failed:\n{res.stdout}\n{res.stderr}"
