"""G09_dedup: Structural WL graph hash and perceptual pHash deduplication."""

from __future__ import annotations

from typing import Literal

import imagehash
import networkx as nx
from PIL import Image

from evacfactory.core.constants import PHASH_HAMMING_MAX, WL_ITER
from evacfactory.core.plugin import Gate, GateContext
from evacfactory.core.schemas import GateResult, SceneSpec


def scene_wl_hash(scene: SceneSpec) -> str:
    """Compute Weisfeiler-Lehman graph hash from SceneSpec."""
    g = nx.Graph()
    for r in sorted(scene.rooms, key=lambda x: x.id):
        attr = f"{r.kind.value}|{r.hazard or 'none'}"
        g.add_node(r.id, a=attr)
    g.add_node("OUT", a="exit|none")
    for d in sorted(scene.doors, key=lambda x: x.id):
        g.add_edge(d.a, d.b, b="1" if d.blocked else "0")
    return str(nx.weisfeiler_lehman_graph_hash(g, node_attr="a", edge_attr="b", iterations=WL_ITER))


class G09Dedup(Gate):
    gate_id: str = "G09_dedup"
    level: Literal["scene", "item", "build"] = "build"

    def check(self, ctx: GateContext) -> GateResult:
        items = ctx.accepted_items
        scenes = ctx.accepted_scenes
        seen_wl: dict[tuple[str, str, str], str] = {}
        dup_struct: list[str] = []

        for it in items:
            if it.parent_scene_id is not None:
                continue
            sc = scenes.get(it.scene_id)
            if sc is None:
                continue
            wl = scene_wl_hash(sc)
            key = (str(getattr(it.skill_id, "value", it.skill_id)), it.render_version, wl)
            if key in seen_wl and seen_wl[key] != it.scene_id:
                dup_struct.append(it.item_id)
            else:
                seen_wl[key] = it.scene_id

        dup_phash: list[str] = []
        if ctx.build_dir is not None:
            phashes: list[tuple[str, str, imagehash.ImageHash]] = []
            seen_scenes: set[str] = set()
            for it in items:
                if it.parent_scene_id is not None:
                    continue
                if it.scene_id in seen_scenes or not it.image_path:
                    continue
                seen_scenes.add(it.scene_id)
                img_p = ctx.build_dir / it.image_path
                if not img_p.exists():
                    continue
                ph = imagehash.phash(Image.open(img_p))
                for prev_sid, prev_style, prev_ph in phashes:
                    if prev_style == it.render_version and (ph - prev_ph) <= PHASH_HAMMING_MAX:
                        dup_phash.append(f"{it.scene_id}~{prev_sid}")
                phashes.append((it.scene_id, it.render_version, ph))

        if dup_struct:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                value={"dup_struct": len(dup_struct), "dup_phash": len(dup_phash)},
                reason_code="DUP_STRUCT",
                detail={"dup_struct": dup_struct[:10]},
            )
        if dup_phash:
            return GateResult(
                gate=self.gate_id,
                passed=False,
                value={"dup_struct": 0, "dup_phash": len(dup_phash)},
                reason_code="DUP_PHASH",
                detail={"dup_phash": dup_phash[:10]},
            )
        return GateResult(
            gate=self.gate_id,
            passed=True,
            value={"wl_classes": len(seen_wl), "dup_struct": 0, "dup_phash": 0},
        )


GATE = G09Dedup()
