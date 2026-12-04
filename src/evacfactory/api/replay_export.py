"""Static offline replay bundle exporter (`evacfactory export-replay`)."""

from __future__ import annotations

import json
import shutil
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from evacfactory.api.deps import BuildStore
from evacfactory.api.models import PublicItem
from evacfactory.core.config import load_models_config
from evacfactory.core.io import ensure_dir
from evacfactory.core.schemas import Item, Variant
from evacfactory.harness.replay import ReplayStore
from evacfactory.harness.scoring import score_response


@dataclass
class ReplayExportSummary:
    out_dir: Path
    n_items: int
    n_groups: int
    total_bytes: int


def _select_stratified_groups(items: list[Item], max_items: int) -> list[Item]:
    by_group: dict[str, list[Item]] = defaultdict(list)
    for it in items:
        by_group[it.group_id].append(it)

    # Order groups deterministically, prioritizing groups with twins
    groups_sorted = sorted(
        by_group.values(),
        key=lambda g: (-len(g), g[0].skill_id.value, g[0].difficulty.band.value, g[0].group_id),
    )

    selected: list[Item] = []
    for grp in groups_sorted:
        if len(selected) + len(grp) > max_items and selected:
            continue
        selected.extend(sorted(grp, key=lambda x: x.variant.value))
        if len(selected) >= max_items:
            break
    return selected[:max_items]


def export_replay(
    build_dir: Path,
    runs_dirs: list[Path],
    out_dir: Path,
    *,
    max_items: int = 400,
) -> ReplayExportSummary:
    """Export a self-contained static replay bundle under `out_dir` (<= 150 MB)."""
    store = BuildStore(build_dir)
    all_items = store.list_items()
    chosen = _select_stratified_groups(all_items, min(max_items, 400))

    ensure_dir(out_dir)
    items_out = ensure_dir(out_dir / "items")
    images_out = ensure_dir(out_dir / "images")
    overlays_out = ensure_dir(out_dir / "overlays")
    meta_out = ensure_dir(out_dir / "render_meta")
    resp_out = ensure_dir(out_dir / "responses")

    replay = ReplayStore()
    for rdir in runs_dirs:
        if rdir.exists():
            replay.load_dir(rdir)

    all_baselines = store.load_baselines()
    audit_summary = store.load_audit_summary()
    audit_ids = set(audit_summary.get("item_ids", []))

    public_list: list[dict[str, Any]] = []
    seen_groups: set[str] = set()
    flips_by_orig_scene: dict[str, dict[str, str]] = defaultdict(dict)
    group_map: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for it in chosen:
        seen_groups.add(it.group_id)
        pub = PublicItem.from_item(it).model_dump()
        public_list.append(pub)
        group_map[it.group_id].append(pub)

        # Copy image
        img_src = store.image_path(it.image_sha256)
        if img_src is not None and img_src.is_file():
            dst_img = ensure_dir(images_out / it.image_sha256[:2]) / f"{it.image_sha256}.png"
            if not dst_img.exists():
                shutil.copy2(img_src, dst_img)

        # Copy overlay
        ov_src = store.overlay_path(it.item_id)
        if ov_src is not None and ov_src.is_file():
            dst_ov = overlays_out / f"{it.item_id}.png"
            if not dst_ov.exists():
                shutil.copy2(ov_src, dst_ov)

        # Copy render_meta
        rm = store.get_render_meta(it.scene_id, variant=it.variant.value)
        if rm is not None:
            rm_dst = meta_out / f"{it.scene_id}.json"
            if not rm_dst.exists():
                rm_dst.write_text(rm.model_dump_json(indent=2), encoding="utf-8")

        # Record precomputed flip twins
        if it.variant == Variant.FLIP:
            sc = store.get_scene(it.scene_id)
            if sc is not None and sc.parent_scene_id and sc.edit is not None:
                flips_by_orig_scene[sc.parent_scene_id][sc.edit.target_id] = it.item_id

        # Per-item bundle JSON (public + revealed + proof)
        skill_baselines: dict[str, Any] = {}
        for bname, bdata in all_baselines.items():
            if isinstance(bdata, dict) and "by_skill" in bdata:
                sdata = bdata["by_skill"].get(it.skill_id.value)
                if sdata is not None:
                    skill_baselines[bname] = sdata
        item_payload = {
            "public": pub,
            "full": it.model_dump(),
            "proof": {
                "gates": {k: v.model_dump() for k, v in it.gates.items()},
                "oracle": it.oracle.model_dump(),
                "shortcut": it.shortcut.model_dump() if it.shortcut else None,
                "baselines": skill_baselines,
                "audit": {"in_sample": it.item_id in audit_ids},
            },
        }
        (items_out / f"{it.item_id}.json").write_text(
            json.dumps(item_payload, indent=2), encoding="utf-8"
        )

    # Export responses per model
    by_model: dict[str, dict[str, Any]] = defaultdict(dict)
    chosen_map = {it.item_id: it for it in chosen}
    for (iid, mid, pv), resp in replay._store.items():
        if iid not in chosen_map:
            continue
        it = chosen_map[iid]
        sc = store.get_scene(it.scene_id)
        score = score_response(it, sc, resp)
        by_model[mid][f"{iid}:{pv}"] = {
            "item_id": iid,
            "model_id": mid,
            "prompt_variant": pv,
            "source": "replay",
            "parsed": resp.parsed,
            "parse_ok": resp.parse_ok,
            "format_failure": resp.format_failure,
            "correct": score.correct,
            "score_value": score.score_value,
            "severity": score.severity.value if score.severity else None,
            "failure_modes": score.failure_modes,
            "gold": it.answer,
            "latency_ms": resp.latency_ms,
        }

    for mid, mdata in by_model.items():
        safe_mid = mid.replace("/", "_").replace(":", "_")
        (resp_out / f"{safe_mid}.json").write_text(json.dumps(mdata, indent=2), encoding="utf-8")

    # models.json
    models_out: list[dict[str, Any]] = []
    try:
        cfg = load_models_config(Path("configs/models.yaml"))
        for m in cfg.models:
            models_out.append(
                {
                    "model_id": m.id,
                    "provider": m.provider,
                    "live": False,
                    "replay_items": len(by_model.get(m.id, {})),
                }
            )
    except Exception:
        pass
    for mid, mdata in by_model.items():
        if not any(x["model_id"] == mid for x in models_out):
            models_out.append(
                {
                    "model_id": mid,
                    "provider": "replay",
                    "live": False,
                    "replay_items": len(mdata),
                }
            )
    (out_dir / "models.json").write_text(json.dumps(models_out, indent=2), encoding="utf-8")

    # results.json
    results_src = next(
        (
            p
            for p in (
                Path("reports/summary.json"),
                Path("tests/fixtures/results_sample.json"),
            )
            if p.is_file()
        ),
        None,
    )
    if results_src is not None:
        shutil.copy2(results_src, out_dir / "results.json")
    else:
        (out_dir / "results.json").write_text(
            json.dumps({"models": [], "by_skill_band": [], "gvs": {}, "safety": {}}),
            encoding="utf-8",
        )

    # validity_card.json
    card_src = next(
        (
            p
            for p in (Path("validity_card.json"), Path("reports/validity_card.json"))
            if p.is_file()
        ),
        None,
    )
    if card_src is not None:
        shutil.copy2(card_src, out_dir / "validity_card.json")
    else:
        (out_dir / "validity_card.json").write_text(
            json.dumps({"status": "pending_phase9", "build": build_dir.name}),
            encoding="utf-8",
        )

    index_payload = {
        "n_items": len(public_list),
        "n_groups": len(seen_groups),
        "items": public_list,
        "groups": dict(group_map),
        "flips": dict(flips_by_orig_scene),
    }
    (out_dir / "index.json").write_text(json.dumps(index_payload, indent=2), encoding="utf-8")

    total_bytes = sum(p.stat().st_size for p in out_dir.rglob("*") if p.is_file())
    if total_bytes > 150 * 1024 * 1024:
        raise ValueError(f"Replay bundle exceeds 150 MB limit ({total_bytes} bytes)")

    return ReplayExportSummary(
        out_dir=out_dir,
        n_items=len(public_list),
        n_groups=len(seen_groups),
        total_bytes=total_bytes,
    )
