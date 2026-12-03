"""Generate pilot report (reports/pilot.md) from scored pilot runs."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from evacfactory.analysis.stats import wilson_ci
from evacfactory.core.io import read_jsonl
from evacfactory.core.schemas import Response


def generate_pilot_report(run_dirs: list[Path], out_path: Path) -> Path:
    lines: list[str] = ["# Pilot Evaluation Report", ""]
    best_hard_acc = 0.0
    easy_accs: list[float] = []
    max_ff_rate = 0.0

    for rdir in run_dirs:
        scores_p = rdir / "scores.parquet"
        resp_p = rdir / "responses.jsonl"
        if not scores_p.exists():
            continue
        df = pd.read_parquet(scores_p)
        resps: list[Response] = read_jsonl(resp_p, model=Response) if resp_p.exists() else []
        ff_rate = (sum(1 for r in resps if r.format_failure) / len(resps)) if resps else 0.0
        max_ff_rate = max(max_ff_rate, ff_rate)

        lines.append(f"## Run `{rdir.name}` (n={len(df)}, format_failure={ff_rate:.1%})")
        lines.append("")
        lines.append("| Model | Band | n | Accuracy | 95% Wilson CI |")
        lines.append("|---|---|---:|---:|---|")
        for (mid, band), grp in df.groupby(["model_id", "band"]):
            k = int(grp["correct"].sum())
            n = len(grp)
            acc = k / n if n else 0.0
            lo, hi = wilson_ci(k, n)
            lines.append(f"| {mid} | {band} | {n} | {acc:.1%} | [{lo:.1%}, {hi:.1%}] |")
            if band == "hard":
                best_hard_acc = max(best_hard_acc, acc)
            if band == "easy":
                easy_accs.append(acc)
        lines.append("")

    lines.append("## Decision")
    if max_ff_rate > 0.05:
        lines.append("- **ACTION:** Format failure > 5% — fix shared prompt/parser before scaling.")
    elif easy_accs and min(easy_accs) < 0.60:
        lines.append(
            "- **ACTION:** Easy-band accuracy < 60% — inspect 20 errors for rendering/prompt issues."
        )
    elif best_hard_acc >= 0.90:
        lines.append(
            "- **ACTION:** Hard-band accuracy >= 90% — escalate difficulty knobs & enable degradation 1-2."
        )
    else:
        lines.append("- **ACTION:** Proceed — no saturation on hard band and easy band healthy.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=str, required=True, help="Comma-separated run dirs.")
    parser.add_argument("--out", type=Path, default=Path("reports/pilot.md"))
    args = parser.parse_args()
    dirs = [Path(p.strip()) for p in args.run.split(",") if p.strip()]
    out = generate_pilot_report(dirs, args.out)
    print(f"Wrote pilot report to {out}")


if __name__ == "__main__":
    main()
