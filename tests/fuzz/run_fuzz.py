"""Red-team fuzz runner for generation and full Oracle 1 vs Oracle 2 verification."""

from __future__ import annotations

import argparse
import tempfile
from collections import Counter
from pathlib import Path

from evacfactory.core.plugin import GateContext
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.families.evac.layout import GenFail
from evacfactory.families.evac.render.cad import RenderTooDense, render_cad
from evacfactory.families.evac.sampler import TIER0_SKILLS, Sampler, build_group, plan_skills
from evacfactory.families.evac.scene import sample_scene
from evacfactory.verify.gates.g01_schema import GATE as G01
from evacfactory.verify.gates.g06_oracle_agree import GATE as G06


def run_fuzz(start: int, end: int, stage: str, log_path: Path | None = None) -> dict[str, int]:
    counts: Counter[str] = Counter()
    sampler = Sampler()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for idx in range(start, end):
            counts["total_seeds"] += 1
            try:
                scene = sample_scene(7, idx, tier=0)
            except GenFail:
                counts["GEN_FAIL"] += 1
                continue
            g1 = G01.check(GateContext(scene=scene))
            if not g1.passed:
                counts["G01_FAIL"] += 1
                continue
            counts["G01_PASS"] += 1

            if stage == "generation":
                continue

            try:
                res = render_cad(scene, tmp_dir, content_addressed=True)
            except RenderTooDense:
                counts["RENDER_TOO_DENSE"] += 1
                continue

            streams = make_streams(scene_seed(7, idx))
            for qidx, sid in enumerate(plan_skills(scene, streams.questions, tier=0), start=1):
                sk = TIER0_SKILLS[sid]
                item, rej = build_group(
                    scene,
                    sk,
                    qidx,
                    "b0007-t0",
                    streams.questions,
                    sampler,
                    image_path=str(res.image_path),
                    image_sha256=res.image_sha256,
                )
                if item is None:
                    counts[f"SKIP_{rej}"] += 1
                    continue
                counts["ITEMS_BUILT"] += 1
                g6 = G06.check(
                    GateContext(
                        scene=scene,
                        item=item,
                        render_meta=res.render_meta,
                        image_path=res.image_path,
                    )
                )
                if g6.passed:
                    counts["O2_AGREE"] += 1
                else:
                    counts["O2_DISAGREE"] += 1

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(f"## Fuzz {stage} [{start}:{end}]\n\n")
            for k, v in sorted(counts.items()):
                f.write(f"- `{k}`: {v}\n")
            f.write("\n")

    return dict(counts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=str, default="0:100")
    parser.add_argument("--stage", type=str, default="generation", choices=["generation", "full"])
    parser.add_argument("--log", type=Path, default=None)
    args = parser.parse_args()
    a, b = (int(x) for x in args.seeds.split(":"))
    res = run_fuzz(a, b, args.stage, args.log)
    print(res)


if __name__ == "__main__":
    main()
