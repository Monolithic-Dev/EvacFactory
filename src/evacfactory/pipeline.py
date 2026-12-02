"""Dataset generation pipeline (Phase 3: generate_items + build --no-verify)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evacfactory.core.io import ensure_dir, write_jsonl
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import Band, Item, Rejection, SceneSpec, SkillId
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.layout import GenFail
from evacfactory.families.evac.render.cad import RenderTooDense, render_cad
from evacfactory.families.evac.sampler import TIER0_SKILLS, Sampler, build_group, plan_skills
from evacfactory.families.evac.scene import sample_scene


@dataclass
class ItemBundle:
    scene: SceneSpec
    items: list[Item]
    rejections: list[Rejection]


def _now_iso() -> str:
    return datetime.now(tz=UTC).isoformat()


def generate_items(
    base_seed: int,
    n: int,
    tier: int = 0,
    skills: list[SkillId] | None = None,
    knobs: EvacKnobs | None = None,
    band: Band | None = None,
    *,
    out_dir: Path | None = None,
    render: bool = True,
) -> Iterator[ItemBundle]:
    """Yield ItemBundle(scene, items, rejections) for `n` scenes."""
    build_id = f"b{base_seed:04d}-t{tier}"
    sampler = Sampler()

    for idx in range(n):
        streams = make_streams(scene_seed(base_seed, idx))
        try:
            scene = sample_scene(base_seed, idx, knobs=knobs, band=band, tier=tier)
        except GenFail:
            yield ItemBundle(
                scene=SceneSpec.model_construct(scene_id=f"evac-s{base_seed:04d}-n{idx:04d}"),
                items=[],
                rejections=[
                    Rejection(
                        record_id=f"evac-s{base_seed:04d}-n{idx:04d}",
                        gate="G01_schema",
                        reason_code="GEN_FAIL",
                        ts=_now_iso(),
                    )
                ],
            )
            continue

        img_rel = ""
        img_sha = ""
        if render and out_dir is not None:
            try:
                res = render_cad(scene, out_dir, content_addressed=True)
                img_rel = str(res.image_path.relative_to(out_dir)).replace("\\", "/")
                img_sha = res.image_sha256
            except RenderTooDense:
                yield ItemBundle(
                    scene=scene,
                    items=[],
                    rejections=[
                        Rejection(
                            record_id=scene.scene_id,
                            gate="G07_min_stroke",
                            reason_code="RENDER_TOO_DENSE",
                            ts=_now_iso(),
                        )
                    ],
                )
                continue

        chosen_skills = (
            skills if skills is not None else plan_skills(scene, streams.questions, tier=tier)
        )
        items: list[Item] = []
        rejections: list[Rejection] = []

        for qidx, sid in enumerate(chosen_skills, start=1):
            skill = TIER0_SKILLS.get(sid)
            if skill is None:
                continue
            item, rej_code = build_group(
                scene=scene,
                skill=skill,
                qidx=qidx,
                build_id=build_id,
                rng=streams.questions,
                sampler=sampler,
                image_path=img_rel,
                image_sha256=img_sha,
            )
            if item is not None:
                items.append(item)
            elif rej_code is not None:
                rejections.append(
                    Rejection(
                        record_id=f"{scene.scene_id}-q{qidx:02d}-orig",
                        gate="G03_margin" if rej_code == "MARGIN_FAIL" else "G02_precondition",
                        reason_code=rej_code,
                        ts=_now_iso(),
                    )
                )

        yield ItemBundle(scene=scene, items=items, rejections=rejections)


def build_dataset(
    base_seed: int,
    n: int,
    tier: int,
    out_dir: Path,
    skills: list[SkillId] | None = None,
    knobs: EvacKnobs | None = None,
    band: Band | None = None,
) -> dict[str, Any]:
    """Run generate_items and write scenes.jsonl, items.jsonl, rejections.jsonl to `out_dir`."""
    ensure_dir(out_dir)
    scenes: list[SceneSpec] = []
    items: list[Item] = []
    rejections: list[Rejection] = []

    for bundle in generate_items(
        base_seed=base_seed,
        n=n,
        tier=tier,
        skills=skills,
        knobs=knobs,
        band=band,
        out_dir=out_dir,
        render=True,
    ):
        if bundle.items or not bundle.rejections or bundle.rejections[0].reason_code != "GEN_FAIL":
            scenes.append(bundle.scene)
        items.extend(bundle.items)
        rejections.extend(bundle.rejections)

    write_jsonl(out_dir / "scenes.jsonl", scenes)
    write_jsonl(out_dir / "items.jsonl", items)
    write_jsonl(out_dir / "rejections.jsonl", rejections)
    return {
        "scenes": len(scenes),
        "items": len(items),
        "rejections": len(rejections),
        "out_dir": str(out_dir),
    }
