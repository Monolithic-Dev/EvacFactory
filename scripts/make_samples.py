"""Create a stratified, reproducible sample bundle in data/samples/."""

from __future__ import annotations

import argparse
import json
import shutil
from collections import defaultdict
from pathlib import Path

import numpy as np

from evacfactory.core.io import ensure_dir, read_jsonl, write_jsonl
from evacfactory.core.schemas import Item, SceneSpec


def make_samples(build_dir: Path, n: int, seed: int, out_dir: Path) -> Path:
    items: list[Item] = read_jsonl(build_dir / "items.jsonl", model=Item)
    scenes_by_id: dict[str, SceneSpec] = {
        s.scene_id: s for s in read_jsonl(build_dir / "scenes.jsonl", model=SceneSpec)
    }

    buckets: dict[tuple[str, str], list[Item]] = defaultdict(list)
    for it in items:
        buckets[(it.skill_id.value, it.difficulty.band.value)].append(it)

    rng = np.random.default_rng(seed)
    keys = sorted(buckets)
    for k in keys:
        perm = rng.permutation(len(buckets[k]))
        buckets[k] = [buckets[k][int(i)] for i in perm]

    chosen: list[Item] = []
    ptrs = {k: 0 for k in keys}
    while len(chosen) < n:
        progressed = False
        for k in keys:
            if ptrs[k] < len(buckets[k]):
                chosen.append(buckets[k][ptrs[k]])
                ptrs[k] += 1
                progressed = True
                if len(chosen) >= n:
                    break
        if not progressed:
            break

    ensure_dir(out_dir)
    chosen_scenes = [
        scenes_by_id[sid] for sid in sorted({it.scene_id for it in chosen}) if sid in scenes_by_id
    ]

    for it in chosen:
        for rel in (it.image_path, it.idbuf_path, it.overlay_path):
            if rel and (build_dir / rel).is_file():
                dst = out_dir / rel
                ensure_dir(dst.parent)
                shutil.copy2(build_dir / rel, dst)
        meta_rel = Path("render_meta") / f"{it.image_sha256}.json"
        if (build_dir / meta_rel).is_file():
            dst = out_dir / meta_rel
            ensure_dir(dst.parent)
            shutil.copy2(build_dir / meta_rel, dst)

    write_jsonl(out_dir / "scenes.jsonl", chosen_scenes)
    write_jsonl(out_dir / "items.jsonl", chosen)

    index = {
        "seed": seed,
        "n_requested": n,
        "n_items": len(chosen),
        "n_scenes": len(chosen_scenes),
        "item_ids": [it.item_id for it in chosen],
    }
    (out_dir / "INDEX.json").write_text(
        json.dumps(index, indent=2, sort_keys=True), encoding="utf-8"
    )
    (out_dir / "README.md").write_text(
        f"# EvacFactory Sample Bundle\n\n"
        f"- **Sampling rule:** Stratified random sample over `(skill_id, band)`.\n"
        f"- **Seed:** `{seed}`\n"
        f"- **Items:** {len(chosen)} across {len(chosen_scenes)} scenes.\n",
        encoding="utf-8",
    )
    return out_dir


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--n", type=int, default=60)
    parser.add_argument("--seed", type=int, default=123)
    parser.add_argument("--out", type=Path, default=Path("data/samples"))
    args = parser.parse_args()
    out = make_samples(args.build, args.n, args.seed, args.out)
    print(f"Wrote sample bundle to {out}")


if __name__ == "__main__":
    main()
