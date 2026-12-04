"""Stratified human audit sampler (`evacfactory audit-sample`)."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from evacfactory.core.constants import AUDIT_N
from evacfactory.core.hashing import sha256_file
from evacfactory.core.io import ensure_dir, iter_jsonl
from evacfactory.core.schemas import Item, Variant
from evacfactory.core.version import git_short_hash


@dataclass
class AuditSample:
    out_dir: Path
    item_ids: list[str]
    manifest_sha256: str
    frozen_commit: str


def draw_sample(
    build_dir: Path,
    n: int = AUDIT_N,
    seed: int = 99,
    out_dir: Path = Path("audit"),
) -> AuditSample:
    """Draw a stratified audit sample over skill x band and write blank auditor sheets + gold.csv."""
    items_path = build_dir / "items.jsonl"
    all_items = list(iter_jsonl(items_path, model=Item)) if items_path.is_file() else []
    # Prefer orig items (Tier 0/1)
    orig_items = [it for it in all_items if it.variant == Variant.ORIG] or all_items

    rng = np.random.default_rng(seed)
    buckets: dict[tuple[str, str], list[Item]] = defaultdict(list)
    for it in orig_items:
        buckets[(it.skill_id.value, it.difficulty.band.value)].append(it)

    for k in sorted(buckets):
        perm = rng.permutation(len(buckets[k]))
        buckets[k] = [buckets[k][int(i)] for i in perm]

    chosen: list[Item] = []
    # First pass: up to 2 per cell
    for k in sorted(buckets):
        take = buckets[k][:2]
        chosen.extend(take)
        buckets[k] = buckets[k][2:]

    # Second pass: round-robin proportional remainder up to n
    target = min(n, len(orig_items))
    keys = sorted(buckets)
    while len(chosen) < target:
        progressed = False
        for k in keys:
            if buckets[k]:
                chosen.append(buckets[k].pop(0))
                progressed = True
                if len(chosen) >= target:
                    break
        if not progressed:
            break
    chosen = chosen[:target]

    ensure_dir(out_dir)
    manifest_path = build_dir / "MANIFEST.json"
    manifest_sha = sha256_file(manifest_path) if manifest_path.is_file() else ""
    frozen_commit = git_short_hash()

    # Blank auditor sheets (no gold answer!)
    for idx in (1, 2, 3):
        sheet = out_dir / f"sheet_auditor{idx}.csv"
        with sheet.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["item_id", "image_path", "question_text", "options", "answer"])
            for it in chosen:
                w.writerow(
                    [
                        it.item_id,
                        it.image_path,
                        it.question_text,
                        json.dumps(it.options or []),
                        "",
                    ]
                )

    # Adjudicator gold.csv
    gold_path = out_dir / "gold.csv"
    with gold_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["item_id", "skill_id", "band", "answer"])
        for it in chosen:
            w.writerow(
                [it.item_id, it.skill_id.value, it.difficulty.band.value, json.dumps(it.answer)]
            )

    info = {
        "build_dir": str(build_dir),
        "n": len(chosen),
        "seed": seed,
        "manifest_sha256": manifest_sha,
        "frozen_commit": frozen_commit,
        "item_ids": [it.item_id for it in chosen],
    }
    (out_dir / "manifest_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

    return AuditSample(
        out_dir=out_dir,
        item_ids=[it.item_id for it in chosen],
        manifest_sha256=manifest_sha,
        frozen_commit=frozen_commit,
    )
