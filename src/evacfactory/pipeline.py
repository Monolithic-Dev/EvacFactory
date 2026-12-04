"""Full build and offline verify pipeline (Phase 6)."""

from __future__ import annotations

import json
import os
import time
from collections import Counter, defaultdict
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from evacfactory.core.constants import ANS_NO_EXIT
from evacfactory.core.hashing import canonical_json, config_hash, sha256_file
from evacfactory.core.io import ensure_dir, read_jsonl, write_jsonl
from evacfactory.core.plugin import GateContext
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import (
    Band,
    GateResult,
    Item,
    MarkerKind,
    Rejection,
    RenderMeta,
    SceneSpec,
    SkillId,
    Variant,
)
from evacfactory.core.version import SCHEMA_VERSION, git_short_hash
from evacfactory.families.evac.knobs import EvacKnobs
from evacfactory.families.evac.layout import GenFail
from evacfactory.families.evac.oracle.graph import best_route, door_midpoint
from evacfactory.families.evac.render import render as render_evac
from evacfactory.families.evac.render.cad import RenderTooDense
from evacfactory.families.evac.render.overlay import draw_overlay
from evacfactory.families.evac.sampler import ALL_SKILLS, Sampler, build_group, plan_skills
from evacfactory.families.evac.scene import sample_scene
from evacfactory.families.evac.twins import TwinResult, build_twins
from evacfactory.verify.baselines.b03_euclid_nearest import evaluate as eval_b03
from evacfactory.verify.baselines.b04_majority_prior import evaluate as eval_b04
from evacfactory.verify.baselines.b08_random import evaluate as eval_b08
from evacfactory.verify.gates.g08_balance import GATE as G08
from evacfactory.verify.gates.g08_balance import NO_EXIT_LIMITS
from evacfactory.verify.gates.registry import run_build_gates, run_item_gates
from evacfactory.verify.oracle2.compare import compare_answers
from evacfactory.verify.oracle2.idbuffer import rasterize, save_idbuf


@dataclass
class ItemBundle:
    scene: SceneSpec
    items: list[Item]
    rejections: list[Rejection]


@dataclass
class ProcessArgs:
    base_seed: int
    index: int
    tier: int
    out_dir_str: str
    skills: list[str] | None = None
    knobs_dict: dict[str, Any] | None = None
    band: str | None = None
    no_verify: bool = False


@dataclass
class SceneOutcome:
    index: int
    scene_id: str
    scenes: list[SceneSpec] = field(default_factory=list)
    items: list[Item] = field(default_factory=list)
    rejections: list[Rejection] = field(default_factory=list)
    funnel: dict[str, int] = field(default_factory=dict)


@dataclass
class BuildReport:
    build_id: str
    out_dir: Path
    n_scenes: int
    n_items: int
    n_rejections: int
    funnel: dict[str, Any]
    wall_s: float


@dataclass
class VerifyReport:
    build_dir: Path
    passed: bool
    manifest_errors: list[str] = field(default_factory=list)
    gate_failures: list[dict[str, Any]] = field(default_factory=list)
    oracle_disagreements: list[str] = field(default_factory=list)
    baselines: dict[str, Any] = field(default_factory=dict)


def _det_ts(scene_id: str) -> str:
    return f"det:{scene_id}"


def _enforce_build_balance(items: list[Item], base_seed: int) -> tuple[list[Item], list[Rejection]]:
    """Apply global quotas after per-scene workers have finished."""
    balance = G08.check(GateContext(accepted_items=items))
    if balance.passed:
        return items, []

    rng = make_streams(scene_seed(base_seed, 0)).questions
    groups: dict[str, list[Item]] = defaultdict(list)
    by_skill: dict[SkillId, list[Item]] = defaultdict(list)
    for item in items:
        groups[item.group_id].append(item)
        if item.variant == Variant.ORIG and isinstance(item.skill_id, SkillId):
            by_skill[item.skill_id].append(item)

    discarded: set[str] = set()
    rejections: list[Rejection] = []
    instructions = (balance.detail or {}).get("instructions", {})
    for skill, originals in by_skill.items():
        if skill in NO_EXIT_LIMITS and len(originals) >= 10:
            unreachable = [item for item in originals if item.answer == ANS_NO_EXIT]
            total = len(originals)
            order = iter(rng.permutation(len(unreachable)))
            remaining = len(unreachable)
            while 0 < remaining < total and remaining / total > NO_EXIT_LIMITS[skill]:
                group = unreachable[int(next(order))].group_id
                discarded.add(group)
                rejections.extend(
                    Rejection(
                        record_id=item.item_id,
                        gate=G08.gate_id,
                        reason_code="BALANCE_NO_EXIT_QUOTA",
                        ts=_det_ts(item.scene_id),
                    )
                    for item in groups[group]
                )
                total -= 1
                remaining -= 1

        if "rebalance_option_pos" not in instructions.get(skill.value, {}).get("need_more", []):
            continue
        choices = [
            item
            for item in originals
            if item.group_id not in discarded and item.options and item.answer in item.options
        ]
        # Assign the most limited option sets first, using a seeded order within each length.
        choices = sorted(
            (choices[int(index)] for index in rng.permutation(len(choices))),
            key=lambda item: len(item.options or []),
        )
        positions: Counter[int] = Counter()
        for original in choices:
            options = list(original.options or [])
            position = min(rng.permutation(len(options)), key=lambda index: positions[int(index)])
            options.remove(original.answer)
            options.insert(int(position), original.answer)
            positions[int(position)] += 1
            for item in groups[original.group_id]:
                item.options = options.copy()
    return [item for item in items if item.group_id not in discarded], rejections


def _route_polyline_px(
    scene: SceneSpec, item: Item, meta: RenderMeta
) -> list[tuple[int, int]] | None:
    if item.skill_id not in (
        SkillId.SK01_REACHABILITY,
        SkillId.SK02_NEAREST_EXIT,
        SkillId.SK06_PERSONA_ROUTE,
        SkillId.SK07_HAZARD_ROUTE,
    ):
        return None
    if not isinstance(item.answer, str) or not item.answer.startswith("Exit "):
        return None
    lbl = item.answer.split()[-1]
    dp = best_route(scene, item.persona, lbl)
    if not dp:
        return None
    ox, oy = meta.plan_origin_px
    p = meta.px_per_cell
    sm = next((m for m in scene.markers if m.kind == MarkerKind.YOU_ARE_HERE), None)
    if sm is None:
        return None
    pts: list[tuple[int, int]] = [(ox + int(round(sm.x * p)), oy + int(round(sm.y * p)))]
    dmap = {d.id: d for d in scene.doors}
    for did in dp:
        d = dmap.get(did)
        if d is not None:
            mx, my = door_midpoint(d)
            pts.append((ox + int(round(mx * p)), oy + int(round(my * p))))
    return pts


def _render_twin(twin: TwinResult, out_dir: Path) -> GateContext:
    scene, item = twin.scene, twin.item
    rendered = render_evac(scene, out_dir)
    meta = rendered.render_meta
    idbuf, flags = rasterize(
        scene, meta.px_per_cell, tuple(meta.plan_origin_px), (meta.width_px, meta.height_px)
    )
    idbuf_path, _, _ = save_idbuf(idbuf, flags, out_dir)
    overlay_path = out_dir / "overlays" / f"{item.item_id}.png"
    draw_overlay(rendered.image_path, meta, item.evidence.elements, overlay_path)
    item.image_path = rendered.image_path.relative_to(out_dir).as_posix()
    item.image_sha256 = rendered.image_sha256
    item.idbuf_path = idbuf_path.relative_to(out_dir).as_posix()
    item.overlay_path = overlay_path.relative_to(out_dir).as_posix()
    return GateContext(
        scene=scene,
        item=item,
        render_meta=meta,
        image_path=rendered.image_path,
        idbuf_path=idbuf_path,
    )


def process_scene(args: ProcessArgs) -> SceneOutcome:
    """Process one scene index end-to-end (picklable top-level worker function)."""
    out_dir = Path(args.out_dir_str)
    scene_id = f"evac-s{args.base_seed:04d}-n{args.index:04d}"
    build_id = f"b{args.base_seed:04d}-t{args.tier}"
    funnel: Counter[str] = Counter()
    funnel["generated"] += 1

    knobs = EvacKnobs(**args.knobs_dict) if args.knobs_dict else None
    band = Band(args.band) if args.band else None
    streams = make_streams(scene_seed(args.base_seed, args.index))

    try:
        scene = sample_scene(args.base_seed, args.index, knobs=knobs, band=band, tier=args.tier)
    except GenFail:
        return SceneOutcome(
            index=args.index,
            scene_id=scene_id,
            rejections=[
                Rejection(
                    record_id=scene_id,
                    gate="G01_schema",
                    reason_code="GEN_FAIL",
                    ts=_det_ts(scene_id),
                )
            ],
            funnel=dict(funnel),
        )

    funnel["G01"] += 1

    try:
        res = render_evac(scene, out_dir, content_addressed=True)
    except RenderTooDense:
        return SceneOutcome(
            index=args.index,
            scene_id=scene_id,
            rejections=[
                Rejection(
                    record_id=scene_id,
                    gate="G07_min_stroke",
                    reason_code="RENDER_TOO_DENSE",
                    ts=_det_ts(scene_id),
                )
            ],
            funnel=dict(funnel),
        )

    img_rel = str(res.image_path.relative_to(out_dir)).replace("\\", "/")
    meta = res.render_meta
    origin = (meta.plan_origin_px[0], meta.plan_origin_px[1])
    size = (meta.width_px, meta.height_px)
    idbuf, flags = rasterize(scene, meta.px_per_cell, origin, size)
    id_path, _, _ = save_idbuf(idbuf, flags, out_dir)
    idbuf_rel = str(id_path.relative_to(out_dir)).replace("\\", "/")

    chosen = (
        [SkillId(s) for s in args.skills]
        if args.skills
        else plan_skills(scene, streams.questions, tier=args.tier)
    )
    sampler = Sampler()
    accepted_items: list[Item] = []
    accepted_scenes = [scene]
    meta_dir = ensure_dir(out_dir / "render_meta")
    rejections: list[Rejection] = []

    for qidx, sid in enumerate(chosen, start=1):
        sk = ALL_SKILLS.get(sid)
        if sk is None or sk.tier > args.tier:
            continue
        ov_rel = f"overlays/{scene.scene_id}-q{qidx:02d}-orig.png"
        item, rej_code = build_group(
            scene=scene,
            skill=sk,
            qidx=qidx,
            build_id=build_id,
            rng=streams.questions,
            sampler=sampler,
            image_path=img_rel,
            image_sha256=res.image_sha256,
            idbuf_path=idbuf_rel,
            overlay_path=ov_rel,
        )
        if item is None:
            if rej_code:
                rejections.append(
                    Rejection(
                        record_id=f"{scene.scene_id}-q{qidx:02d}-orig",
                        gate="G03_margin" if rej_code == "MARGIN_FAIL" else "G02_precondition",
                        reason_code=rej_code,
                        ts=_det_ts(scene_id),
                    )
                )
            continue

        poly = _route_polyline_px(scene, item, meta)
        draw_overlay(
            res.image_path,
            meta,
            item.evidence.elements,
            out_dir / ov_rel,
            route_polyline_px=poly,
        )

        ctx = GateContext(
            scene=scene,
            item=item,
            render_meta=meta,
            image_path=res.image_path,
            idbuf_path=id_path,
        )
        gate_results = {} if args.no_verify else run_item_gates(ctx, stop_on_fail=True)
        for gname, gkey in (
            ("G02_precondition", "G02"),
            ("G03_margin", "G03"),
            ("G04_visibility", "G04"),
            ("G05_ocr", "G05"),
            ("G06_oracle_agree", "G06"),
            ("G07_min_stroke", "G07"),
        ):
            if gname in gate_results and gate_results[gname].passed:
                funnel[gkey] += 1

        failing = [r for r in gate_results.values() if not r.passed]
        if failing:
            f0 = failing[0]
            rejections.append(
                Rejection(
                    record_id=item.item_id,
                    gate=f0.gate,
                    reason_code=f0.reason_code or "GATE_FAIL",
                    value=f0.value,
                    ts=_det_ts(scene_id),
                )
            )
            continue
        if not args.no_verify:
            item.gates = gate_results
        accepted_items.append(item)

        if args.tier == 0:
            continue
        for variant, twin in build_twins(scene, item, sk, streams.questions, qidx=qidx).items():
            try:
                twin_ctx = _render_twin(twin, out_dir)
            except RenderTooDense:
                failed = GateResult(
                    gate="G07_min_stroke", passed=False, reason_code="RENDER_TOO_DENSE"
                )
            else:
                twin_gates = {} if args.no_verify else run_item_gates(twin_ctx)
                failed = next((result for result in twin_gates.values() if not result.passed), None)
                if failed is None:
                    twin.item.gates = twin_gates
                    (meta_dir / f"{twin.item.image_sha256}.json").write_bytes(
                        canonical_json(twin_ctx.render_meta)
                    )
                    accepted_items.append(twin.item)
                    accepted_scenes.append(twin.scene)
                    continue
            item.twins[variant.value] = None
            item.variants_missing.append(variant.value)
            rejections.append(
                Rejection(
                    record_id=twin.item.item_id,
                    gate=failed.gate,
                    reason_code=failed.reason_code or "GATE_FAIL",
                    value=failed.value,
                    ts=_det_ts(twin.scene.scene_id),
                )
            )

    # Write render_meta sidecar after G04 updates visible_frac
    (meta_dir / f"{res.image_sha256}.json").write_bytes(canonical_json(meta))

    return SceneOutcome(
        index=args.index,
        scene_id=scene_id,
        scenes=accepted_scenes,
        items=accepted_items,
        rejections=rejections,
        funnel=dict(funnel),
    )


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
    """Phase-3 compatible iterator yielding ItemBundle per scene."""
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
                        ts=_det_ts(f"evac-s{base_seed:04d}-n{idx:04d}"),
                    )
                ],
            )
            continue

        img_rel = ""
        img_sha = ""
        if render and out_dir is not None:
            try:
                res = render_evac(scene, out_dir, content_addressed=True)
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
                            ts=_det_ts(scene.scene_id),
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
            skill = ALL_SKILLS.get(sid)
            if skill is None or skill.tier > tier:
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
                        ts=_det_ts(scene.scene_id),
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
    """Lightweight Phase-3 build wrapper."""
    rep = build(
        family="evac",
        base_seed=base_seed,
        n=n,
        tier=tier,
        out_dir=out_dir,
        workers=1,
        skills=skills,
        knobs=knobs,
        band=band,
        no_verify=True,
    )
    return {
        "scenes": rep.n_scenes,
        "items": rep.n_items,
        "rejections": rep.n_rejections,
        "out_dir": str(rep.out_dir),
    }


def _write_items_index(items_path: Path, index_path: Path) -> None:
    offsets: dict[str, int] = {}
    with items_path.open("rb") as f:
        while True:
            pos = f.tell()
            line = f.readline()
            if not line:
                break
            if not line.strip():
                continue
            obj = json.loads(line)
            offsets[obj["item_id"]] = pos
    index_path.write_text(json.dumps(offsets, sort_keys=True), encoding="utf-8")


def _write_manifest(build_id: str, cfg_hash: str, out_dir: Path) -> Path:
    files: dict[str, str] = {}
    for p in sorted(out_dir.rglob("*")):
        if p.is_file() and p.name != "MANIFEST.json":
            rel = str(p.relative_to(out_dir)).replace("\\", "/")
            files[rel] = f"sha256:{sha256_file(p)}"
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "build_id": build_id,
        "config_hash": cfg_hash,
        "commit": git_short_hash(),
        "files": files,
    }
    mp = out_dir / "MANIFEST.json"
    mp.write_bytes(canonical_json(manifest))
    return mp


def _build_plugin_family(
    *,
    family: str,
    base_seed: int,
    n: int,
    tier: int,
    out_dir: Path,
    skills: list[str] | None,
    knobs: Any | None,
    band: Band | None,
    no_verify: bool,
) -> BuildReport:
    """Generic plugin-based build path for non-evac families (e.g. gauge)."""
    import evacfactory.families  # noqa: F401
    from evacfactory.core.plugin import get_plugin
    from evacfactory.core.schemas import Difficulty, Family, OracleResult, Variant

    t0 = time.monotonic()
    ensure_dir(out_dir)
    plugin = get_plugin(family)
    knobs_cls = plugin.knobs_model()
    k_inst = knobs if isinstance(knobs, knobs_cls) else knobs_cls()
    build_id = f"b{base_seed:04d}-{family[:1]}{tier}"

    cfg_obj = {
        "family": family,
        "base_seed": base_seed,
        "n": n,
        "tier": tier,
        "knobs": k_inst.model_dump(mode="json"),
        "skills": skills,
        "generator_version": git_short_hash(),
        "schema_version": SCHEMA_VERSION,
    }
    cfg_hash = config_hash(cfg_obj)
    (out_dir / "build_config.json").write_bytes(canonical_json(cfg_obj))

    all_skills = plugin.skills()
    if skills:
        sel = set(skills)
        all_skills = [s for s in all_skills if str(s.skill_id) in sel]

    allowed = plugin.supported_gates() if hasattr(plugin, "supported_gates") else None
    scenes_out: list[dict[str, Any]] = []
    scenes_by_id: dict[str, Any] = {}
    items_out: list[Item] = []
    rejections_out: list[Rejection] = []

    for i in range(n):
        sc = plugin.sample_scene(base_seed, i, k_inst)
        sc = type(sc).model_validate_json(canonical_json(sc))
        rr = plugin.render(sc, out_dir)
        img_rel = str(rr.image_path.relative_to(out_dir)).replace("\\", "/")
        scenes_out.append(sc.model_dump(mode="json"))
        scenes_by_id[sc.scene_id] = sc

        rng = make_streams(scene_seed(base_seed, i)).questions
        for q_idx, sk in enumerate(all_skills, start=1):
            if sk.preconditions(sc):
                continue
            q = sk.build_question(sc, rng)
            gold = plugin.oracle1(sc, q)
            item_id = f"{sc.scene_id}-q{q_idx:02d}-orig"
            it = Item(
                item_id=item_id,
                group_id=f"{sc.scene_id}-q{q_idx:02d}",
                scene_id=sc.scene_id,
                build_id=build_id,
                base_seed=base_seed,
                index=i,
                family=Family(family),
                skill_id=str(q.skill_id),
                variant=Variant.ORIG,
                persona=q.persona,
                question_text=q.question_text,
                answer_type=q.answer_type,
                options=q.options,
                answer=gold.answer,
                answer_aux=gold.answer_aux,
                image_path=img_rel,
                image_sha256=rr.image_sha256,
                idbuf_path="",
                overlay_path="",
                difficulty=Difficulty(
                    score=0.5,
                    band=band or Band.MEDIUM,
                    knobs=k_inst.model_dump(mode="json"),
                ),
                evidence=gold.evidence,
                oracle=OracleResult(
                    o1_answer=gold.answer,
                    o2_answer=None,
                    agree=False,
                    o2_status="not_implemented",
                ),
                severity_rule="minor_only",
            )
            if not no_verify:
                g_res = run_item_gates(
                    GateContext(
                        scene=sc,
                        item=it,
                        render_meta=rr.render_meta,
                        image_path=rr.image_path,
                    ),
                    allowed_gates=allowed,
                )
                it = it.model_copy(update={"gates": g_res})
                failed = [g for g in g_res.values() if not g.passed]
                if failed:
                    rejections_out.append(
                        Rejection(
                            record_id=f"rej-{len(rejections_out) + 1:05d}",
                            scene_id=sc.scene_id,
                            item_id=it.item_id,
                            gate=failed[0].gate,
                            reason_code=failed[0].reason_code or "GATE_FAIL",
                            ts="2026-12-04T00:00:00Z",
                        )
                    )
                    continue
            items_out.append(it)

    write_jsonl(out_dir / "scenes.jsonl", scenes_out)
    write_jsonl(out_dir / "items.jsonl", [it.model_dump(mode="json") for it in items_out])
    write_jsonl(out_dir / "rejections.jsonl", [r.model_dump(mode="json") for r in rejections_out])
    ensure_dir(out_dir / "gates")
    (out_dir / "gates" / "summary.json").write_text(
        json.dumps(
            {
                "n_scenes": len(scenes_out),
                "n_items": len(items_out),
                "n_rejections": len(rejections_out),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    _write_manifest(build_id, cfg_hash, out_dir)
    return BuildReport(
        build_id=build_id,
        out_dir=out_dir,
        n_scenes=len(scenes_out),
        n_items=len(items_out),
        n_rejections=len(rejections_out),
        funnel={
            "n_scenes": len(scenes_out),
            "n_items": len(items_out),
            "n_rejections": len(rejections_out),
        },
        wall_s=time.monotonic() - t0,
    )


def build(
    family: str = "evac",
    base_seed: int = 7,
    n: int = 400,
    tier: int = 0,
    out_dir: Path = Path("data/builds/b0007-t0"),
    workers: int = 0,
    skills: list[SkillId] | None = None,
    knobs: EvacKnobs | None = None,
    band: Band | None = None,
    no_twins: bool = False,
    no_verify: bool = False,
) -> BuildReport:
    """Full deterministic build pipeline writing all build artifacts and MANIFEST.json."""
    if family != "evac":
        return _build_plugin_family(
            family=family,
            base_seed=base_seed,
            n=n,
            tier=tier,
            out_dir=out_dir,
            skills=[str(s) for s in skills] if skills else None,
            knobs=knobs,
            band=band,
            no_verify=no_verify,
        )
    _ = (family, no_twins)
    t0 = time.monotonic()
    ensure_dir(out_dir)
    build_id = f"b{base_seed:04d}-t{tier}"
    knobs_dict = knobs.model_dump(mode="json") if knobs else None
    skill_strs = [s.value for s in skills] if skills else None
    cfg_obj = {
        "family": family,
        "base_seed": base_seed,
        "n": n,
        "tier": tier,
        "knobs": knobs_dict,
        "skills": skill_strs,
        "generator_version": git_short_hash(),
        "schema_version": SCHEMA_VERSION,
    }
    cfg_hash = config_hash(cfg_obj)
    (out_dir / "build_config.json").write_bytes(canonical_json(cfg_obj))

    args_list = [
        ProcessArgs(
            base_seed=base_seed,
            index=i,
            tier=tier,
            out_dir_str=str(out_dir),
            skills=skill_strs,
            knobs_dict=knobs_dict,
            band=band.value if band else None,
            no_verify=no_verify,
        )
        for i in range(n)
    ]

    w_count = workers if workers > 0 else min(os.cpu_count() or 1, 8)
    if w_count == 1 or n <= 2:
        outcomes = [process_scene(a) for a in args_list]
    else:
        with ProcessPoolExecutor(max_workers=w_count) as pool:
            outcomes = list(pool.map(process_scene, args_list))

    outcomes.sort(key=lambda o: o.index)

    scenes: list[SceneSpec] = []
    items: list[Item] = []
    rejections: list[Rejection] = []
    funnel: Counter[str] = Counter()

    for oc in outcomes:
        scenes.extend(oc.scenes)
        items.extend(oc.items)
        rejections.extend(oc.rejections)
        for k, v in oc.funnel.items():
            funnel[k] += v

    scenes_by_id = {s.scene_id: s for s in scenes}
    build_gate_res: dict[str, GateResult] = {}
    if not no_verify and items:
        items, balance_rejections = _enforce_build_balance(items, base_seed)
        rejections.extend(balance_rejections)
        build_gate_res = run_build_gates(items, scenes_by_id, out_dir)
        funnel["G09"] = (
            len(items)
            if build_gate_res.get("G09_dedup", GateResult(gate="G09_dedup", passed=True)).passed
            else 0
        )
        funnel["G08"] = (
            len(items)
            if build_gate_res.get("G08_balance", GateResult(gate="G08_balance", passed=True)).passed
            else 0
        )
    funnel["final"] = len(items)

    write_jsonl(out_dir / "scenes.jsonl", scenes)
    items_path = write_jsonl(out_dir / "items.jsonl", items)
    write_jsonl(out_dir / "rejections.jsonl", rejections)
    _write_items_index(items_path, out_dir / "items.index.json")

    rej_counts = Counter(r.reason_code for r in rejections)
    gates_dir = ensure_dir(out_dir / "gates")
    summary_obj = {
        "build_id": build_id,
        "funnel": dict(funnel),
        "top_rejections": rej_counts.most_common(10),
        "build_gates": {k: v.model_dump(mode="json") for k, v in build_gate_res.items()},
    }
    (gates_dir / "summary.json").write_bytes(canonical_json(summary_obj))

    _write_manifest(build_id, cfg_hash, out_dir)
    wall_s = round(time.monotonic() - t0, 3)

    return BuildReport(
        build_id=build_id,
        out_dir=out_dir,
        n_scenes=sum(scene.parent_scene_id is None for scene in scenes),
        n_items=len(items),
        n_rejections=len(rejections),
        funnel=summary_obj,
        wall_s=wall_s,
    )


def verify_build(
    build_dir: Path,
    sample: int = 0,
    strict: bool = False,
) -> VerifyReport:
    """Offline verification of MANIFEST hashes, gates, Oracle 1/2, and baselines."""
    manifest_p = build_dir / "MANIFEST.json"
    if not manifest_p.exists():
        return VerifyReport(
            build_dir=build_dir, passed=False, manifest_errors=["MANIFEST.json missing"]
        )

    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    files = manifest.get("files", {})
    manifest_errors = [
        f"unlisted: {rel}" for rel in ("items.jsonl", "scenes.jsonl") if rel not in files
    ]
    build_root = build_dir.resolve()
    for rel, expected_hash in files.items():
        fp = (build_root / rel).resolve()
        if not fp.is_relative_to(build_root):
            manifest_errors.append(f"path_outside_build: {rel}")
            continue
        if not fp.is_file():
            manifest_errors.append(f"missing: {rel}")
            continue
        actual = f"sha256:{sha256_file(fp)}"
        if actual != expected_hash:
            manifest_errors.append(f"hash_mismatch: {rel}")
    if manifest_errors:
        return VerifyReport(build_dir, False, manifest_errors)

    cfg_p = build_dir / "build_config.json"
    build_family = "evac"
    if cfg_p.is_file():
        build_family = json.loads(cfg_p.read_text(encoding="utf-8")).get("family", "evac")
    item_gates = {"G01_schema", "G03_margin", "G06_oracle_agree", "G07_min_stroke"}
    build_gates = {"G09_dedup", "G12_determinism"}
    if build_family == "gauge":
        from evacfactory.families.gauge import GaugePlugin
        from evacfactory.families.gauge.schemas import GaugeScene

        scenes = read_jsonl(build_dir / "scenes.jsonl", model=GaugeScene)
        supported = set(GaugePlugin().supported_gates())
        item_gates &= supported
        build_gates &= supported
    elif build_family == "evac":
        scenes = read_jsonl(build_dir / "scenes.jsonl", model=SceneSpec)
        supported = None
    else:
        return VerifyReport(build_dir, False, [f"unknown build family: {build_family}"])
    items: list[Item] = read_jsonl(build_dir / "items.jsonl", model=Item)
    scenes_by_id = {s.scene_id: s for s in scenes}

    gate_failures: list[dict[str, Any]] = []
    oracle_disagreements: list[str] = []
    if not items:
        gate_failures.append({"item_id": "<build>", "gate": "G01_schema", "reason": "no_items"})

    for idx, it in enumerate(items):
        sc = scenes_by_id.get(it.scene_id)
        if sc is None:
            gate_failures.append(
                {"item_id": it.item_id, "gate": "G01_schema", "reason": "missing_scene"}
            )
            continue
        meta_p = build_dir / "render_meta" / f"{it.image_sha256}.json"
        if not meta_p.is_file():
            meta_p = build_dir / "render_meta" / f"{it.scene_id}.json"
        meta = (
            RenderMeta.model_validate_json(meta_p.read_text(encoding="utf-8"))
            if meta_p.exists()
            else None
        )
        ctx = GateContext(
            scene=sc,
            item=it,
            render_meta=meta,
            image_path=build_dir / it.image_path if it.image_path else None,
            idbuf_path=build_dir / it.idbuf_path if it.idbuf_path else None,
        )
        if strict:
            artifacts = [ctx.image_path, meta_p]
            if ctx.idbuf_path is not None:
                artifacts.extend(
                    (ctx.idbuf_path, ctx.idbuf_path.with_name(f"{ctx.idbuf_path.stem}_flags.png"))
                )
            missing_artifacts = [
                str(artifact)
                for artifact in artifacts
                if artifact is not None
                and (
                    not artifact.resolve().is_relative_to(build_root)
                    or artifact.resolve().relative_to(build_root).as_posix() not in files
                )
            ]
            if missing_artifacts:
                manifest_errors.extend(f"unlisted: {artifact}" for artifact in missing_artifacts)
                continue
        if strict and build_family == "evac" and ctx.idbuf_path is None:
            gate_failures.append(
                {"item_id": it.item_id, "gate": "G06_oracle_agree", "reason": "missing_idbuf_path"}
            )

        allowed = supported if strict else item_gates.copy()
        if not strict and idx < sample:
            allowed.update({"G04_visibility", "G05_ocr"} if supported is None else supported)
        results = run_item_gates(ctx, stop_on_fail=False, allowed_gates=allowed)
        for gate, result in results.items():
            if not result.passed:
                gate_failures.append(
                    {"item_id": it.item_id, "gate": gate, "reason": result.reason_code}
                )
        if "G06_oracle_agree" in results and (
            not results["G06_oracle_agree"].passed
            or (
                build_family == "evac"
                and not compare_answers(
                    it.skill_id, it.answer_type, it.answer, it.oracle.o2_answer
                ).agree
            )
        ):
            oracle_disagreements.append(it.item_id)

    for gate, result in run_build_gates(
        items, scenes_by_id, build_dir, allowed_gates=supported if strict else build_gates
    ).items():
        if not result.passed:
            gate_failures.append({"item_id": "<build>", "gate": gate, "reason": result.reason_code})

    baselines = (
        {
            "B03": eval_b03(items, scenes_by_id),
            "B04": eval_b04(items),
            "B08": eval_b08(items),
        }
        if build_family == "evac"
        else {}
    )

    passed = not manifest_errors and not gate_failures and not oracle_disagreements
    return VerifyReport(
        build_dir=build_dir,
        passed=passed,
        manifest_errors=manifest_errors,
        gate_failures=gate_failures,
        oracle_disagreements=oracle_disagreements,
        baselines=baselines,
    )
