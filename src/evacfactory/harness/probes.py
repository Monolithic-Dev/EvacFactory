"""Graph-extraction probe (perception vs reasoning) and F1 scoring."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from evacfactory.core.config import ModelEntry, ModelsConfig, load_models_config
from evacfactory.core.io import ensure_dir, read_jsonl, write_jsonl
from evacfactory.core.schemas import Item, ProbeResult, SceneSpec
from evacfactory.harness.adapters.base import ModelAdapter
from evacfactory.harness.adapters.registry import build_adapter
from evacfactory.harness.parse import extract_first_json_object
from evacfactory.harness.prompts import load_prompts


@dataclass(frozen=True)
class ProbeTruth:
    open_edges: set[frozenset[str]]
    blocked_edges: set[frozenset[str]]
    exits: set[tuple[str, str, bool]]


@dataclass(frozen=True)
class ProbePred:
    open_edges: set[frozenset[str]]
    blocked_edges: set[frozenset[str]]
    exits: set[tuple[str, str, bool]]
    raw_edges: list[list[str]]
    raw_blocked: list[list[str]]
    raw_exits: list[dict[str, Any]]


def _norm(s: str) -> str:
    return " ".join(s.strip().casefold().split())


def truth_graph(scene: SceneSpec) -> ProbeTruth:
    """Extract ground-truth label-level open/blocked edges and exits from `scene`."""
    lbl = {r.id: _norm(r.label) for r in scene.rooms}
    open_edges: set[frozenset[str]] = set()
    blocked_edges: set[frozenset[str]] = set()
    exits: set[tuple[str, str, bool]] = set()

    for d in scene.doors:
        if d.b == "OUT":
            if d.exit_label:
                exits.add((_norm(d.exit_label), lbl.get(d.a, d.a), bool(d.blocked)))
        else:
            pair = frozenset((lbl.get(d.a, d.a), lbl.get(d.b, d.b)))
            if len(pair) == 2:
                if d.blocked:
                    blocked_edges.add(pair)
                else:
                    open_edges.add(pair)
    return ProbeTruth(open_edges=open_edges, blocked_edges=blocked_edges, exits=exits)


def parse_probe(raw: str) -> ProbePred:
    """Parse probe JSON output into normalized edge/exit sets."""
    import json

    blob = extract_first_json_object(raw)
    if not blob:
        return ProbePred(set(), set(), set(), [], [], [])
    try:
        obj = json.loads(blob)
    except json.JSONDecodeError:
        return ProbePred(set(), set(), set(), [], [], [])
    if not isinstance(obj, dict):
        return ProbePred(set(), set(), set(), [], [], [])

    raw_edges = [
        list(map(str, e)) for e in obj.get("connections", []) if isinstance(e, list) and len(e) == 2
    ]
    raw_blocked = [
        list(map(str, e)) for e in obj.get("blocked", []) if isinstance(e, list) and len(e) == 2
    ]
    raw_exits = [e for e in obj.get("exits", []) if isinstance(e, dict)]

    open_edges = {
        frozenset((_norm(e[0]), _norm(e[1]))) for e in raw_edges if _norm(e[0]) != _norm(e[1])
    }
    blocked_edges = {
        frozenset((_norm(e[0]), _norm(e[1]))) for e in raw_blocked if _norm(e[0]) != _norm(e[1])
    }
    exits = {
        (
            _norm(str(e.get("label", ""))),
            _norm(str(e.get("attached_to", ""))),
            bool(e.get("blocked", False)),
        )
        for e in raw_exits
    }
    return ProbePred(open_edges, blocked_edges, exits, raw_edges, raw_blocked, raw_exits)


def _set_f1(truth: set[Any], pred: set[Any]) -> float:
    if not truth and not pred:
        return 1.0
    if not truth or not pred:
        return 0.0
    tp = len(truth & pred)
    if tp == 0:
        return 0.0
    p = tp / len(pred)
    r = tp / len(truth)
    return round(2.0 * p * r / (p + r), 4)


def score_probe(
    truth: ProbeTruth,
    pred: ProbePred,
    *,
    run_id: str,
    item_id: str,
    model_id: str,
) -> ProbeResult:
    """Compute edge_f1, blocked_f1, exit_f1, and graph_exact."""
    e_f1 = _set_f1(truth.open_edges, pred.open_edges)
    b_f1 = _set_f1(truth.blocked_edges, pred.blocked_edges)
    x_f1 = _set_f1(truth.exits, pred.exits)
    exact = (
        truth.open_edges == pred.open_edges
        and truth.blocked_edges == pred.blocked_edges
        and truth.exits == pred.exits
    )
    return ProbeResult(
        run_id=run_id,
        item_id=item_id,
        model_id=model_id,
        pred_edges=pred.raw_edges,
        pred_blocked=pred.raw_blocked,
        pred_exits=pred.raw_exits,
        edge_f1=e_f1,
        blocked_f1=b_f1,
        exit_f1=x_f1,
        graph_exact=exact,
    )


async def run_probe(
    build_dir: Path,
    model_ids: list[str],
    *,
    sample: int = 300,
    run_id: str = "r001p",
    models_config: ModelsConfig | None = None,
    models_config_path: Path = Path("configs/models.yaml"),
    runs_root: Path = Path("data/runs"),
    adapters: dict[str, ModelAdapter] | None = None,
) -> list[ProbeResult]:
    """Run graph-extraction probe on `sample` unique scenes."""
    mcfg_all = models_config or load_models_config(models_config_path)
    cfg_by_id = {m.id: m for m in mcfg_all.models}
    items: list[Item] = read_jsonl(build_dir / "items.jsonl", model=Item)
    scenes: dict[str, SceneSpec] = {
        s.scene_id: s for s in read_jsonl(build_dir / "scenes.jsonl", model=SceneSpec)
    }

    # One item per unique scene
    by_scene: dict[str, Item] = {}
    for it in items:
        by_scene.setdefault(it.scene_id, it)
    unique_items = list(by_scene.values())
    rng = np.random.default_rng(abs(hash(run_id)) % (2**31))
    if sample < len(unique_items):
        perm = rng.permutation(len(unique_items))
        unique_items = [unique_items[int(i)] for i in perm[:sample]]

    prompts = load_prompts()
    results: list[ProbeResult] = []
    run_dir = ensure_dir(runs_root / run_id)

    for mid in model_ids:
        mcfg = cfg_by_id.get(mid) or ModelEntry(id=mid, provider="mock", api_model=mid)
        adp = (adapters or {}).get(mid) or build_adapter(mcfg)
        sem = asyncio.Semaphore(max(1, mcfg.concurrency))

        async def _probe_one(
            it: Item,
            adp_ref: ModelAdapter = adp,
            mid_ref: str = mid,
            sem_ref: asyncio.Semaphore = sem,
        ) -> ProbeResult:
            sc = scenes[it.scene_id]
            truth = truth_graph(sc)
            img_p = build_dir / it.image_path
            img_bytes = img_p.read_bytes() if it.image_path and img_p.is_file() else b""
            async with sem_ref:
                res = await adp_ref.answer(
                    system=prompts.system,
                    user_text=prompts.probe_graph,
                    image_png=img_bytes,
                    max_tokens=1200,
                    temperature=0.0,
                )
            pred = parse_probe(res.raw_text)
            return score_probe(truth, pred, run_id=run_id, item_id=it.item_id, model_id=mid_ref)

        results.extend(await asyncio.gather(*[_probe_one(it) for it in unique_items]))

    write_jsonl(run_dir / "probe.jsonl", results)
    return results
