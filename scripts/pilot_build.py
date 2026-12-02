"""Build a stratified pilot dataset (50 easy / 50 medium / 50 hard) without verification."""

from __future__ import annotations

import argparse
from pathlib import Path

from evacfactory.core.io import ensure_dir, write_jsonl
from evacfactory.core.schemas import Band, Item, Rejection, SceneSpec
from evacfactory.pipeline import generate_items


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--n", type=int, default=150)
    parser.add_argument("--out", type=Path, default=Path("data/builds/pilot"))
    args = parser.parse_args()

    ensure_dir(args.out)
    per_band = max(1, args.n // 3)
    scenes: list[SceneSpec] = []
    items: list[Item] = []
    rejections: list[Rejection] = []

    for offset, band in enumerate((Band.EASY, Band.MEDIUM, Band.HARD)):
        for bundle in generate_items(
            base_seed=args.seed + offset * 100,
            n=per_band,
            tier=0,
            band=band,
            out_dir=args.out,
            render=True,
        ):
            if (
                bundle.items
                or not bundle.rejections
                or bundle.rejections[0].reason_code != "GEN_FAIL"
            ):
                scenes.append(bundle.scene)
            items.extend(bundle.items)
            rejections.extend(bundle.rejections)

    write_jsonl(args.out / "scenes.jsonl", scenes)
    write_jsonl(args.out / "items.jsonl", items)
    write_jsonl(args.out / "rejections.jsonl", rejections)
    print(f"Pilot build: scenes={len(scenes)} items={len(items)} rejections={len(rejections)}")


if __name__ == "__main__":
    main()
