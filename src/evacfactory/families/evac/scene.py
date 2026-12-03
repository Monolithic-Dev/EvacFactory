"""Evac scene sampler, legend computation, and EvacPlugin implementation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal, cast

from pydantic import BaseModel

from evacfactory.core.constants import CELL_M
from evacfactory.core.hashing import config_hash
from evacfactory.core.plugin import Oracle2, Plugin, RenderResult, Skill
from evacfactory.core.rng import make_streams, scene_seed
from evacfactory.core.schemas import (
    Band,
    Gold,
    Grid,
    MarkerKind,
    Question,
    RenderConfig,
    RoomKind,
    SceneSpec,
    SceneSpecBase,
    Variant,
)
from evacfactory.core.version import SCHEMA_VERSION
from evacfactory.families.evac.doors import place_doors, place_exits
from evacfactory.families.evac.hazards import assign_blocked, assign_hazards, assign_special_rooms
from evacfactory.families.evac.knobs import EvacKnobs, audited_of, sample_knobs, tier_of
from evacfactory.families.evac.labels import assign_labels
from evacfactory.families.evac.layout import GenFail, build_rooms
from evacfactory.families.evac.markers import place_extinguishers, place_start


def compute_legend_items(scene: SceneSpec) -> list[str]:
    """Return the exact sorted/canonical legend ids present in `scene`."""
    items: list[str] = []
    if any(not d.blocked and d.b != "OUT" for d in scene.doors):
        items.append("open_door")
    if any(d.blocked for d in scene.doors):
        items.append("blocked_door")
    exits = [d for d in scene.doors if d.b == "OUT"]
    if exits:
        items.append("exit")
    if any(not d.step_free for d in exits):
        items.append("exit_steps")
    if any(d.step_free for d in exits):
        items.append("exit_ramp")
    if any(r.hazard == "fire" for r in scene.rooms):
        items.append("fire")
    if any(m.kind == MarkerKind.YOU_ARE_HERE for m in scene.markers):
        items.append("you_are_here")
    if any(r.kind == RoomKind.STAIR for r in scene.rooms):
        items.append("stairs")
    if any(r.kind == RoomKind.LIFT for r in scene.rooms):
        items.append("lift")
    if any(m.kind == MarkerKind.EXTINGUISHER for m in scene.markers):
        items.append("extinguisher")
    if any(m.kind == MarkerKind.ASSEMBLY_POINT for m in scene.markers):
        items.append("assembly_point")
    if scene.knobs.scale_bar:
        items.append("scale_bar")
    items.append("north_arrow")
    return items


def sample_scene(
    base_seed: int,
    index: int,
    knobs: EvacKnobs | None = None,
    band: Band | None = None,
    tier: int = 0,
) -> SceneSpec:
    """Deterministically generate and validate a SceneSpec from (base_seed, index)."""
    s_seed = scene_seed(base_seed, index)
    streams = make_streams(s_seed)

    if knobs is None:
        knobs = sample_knobs(streams.layout, band=band, tier=tier)

    scene_id = f"evac-s{base_seed:04d}-n{index:04d}"
    cfg_hash = config_hash(knobs.model_dump(mode="json"))

    for _attempt in range(20):
        w, h, rooms = build_rooms(knobs, streams)
        doors = place_doors(rooms, knobs.loop_density, knobs.label_density, streams.doors)
        exits = place_exits(rooms, doors, w, h, knobs.n_exits, streams.doors)
        all_doors = doors + exits

        assign_special_rooms(rooms, all_doors, knobs, streams.hazards)
        start_marker = place_start(rooms, all_doors, streams.labels)
        markers = [start_marker] + place_extinguishers(
            rooms, [start_marker], knobs.n_extinguishers, streams.labels
        )
        assign_hazards(rooms, knobs.n_hazards, streams.hazards, {start_marker.room_id})
        assign_blocked(all_doors, knobs.n_blocked, streams.doors)
        assign_labels(rooms, streams.labels)

        north = cast(Literal[0, 90, 180, 270], knobs.north_deg)
        spec = SceneSpec(
            scene_id=scene_id,
            parent_scene_id=None,
            variant=Variant.ORIG,
            seed=s_seed,
            base_seed=base_seed,
            index=index,
            config_hash=cfg_hash,
            knobs=knobs,
            grid=Grid(cell_m=CELL_M, width=w, height=h),
            north_deg=north,
            rooms=rooms,
            doors=all_doors,
            markers=markers,
            legend_items=[],
            render=RenderConfig(
                style=knobs.style,
                resolution_long_side=knobs.resolution_long_side,
                degradation=knobs.degradation,
                label_lang=knobs.label_lang,
            ),
            tier=tier_of(knobs),
            audited=audited_of(knobs),
        )
        spec.legend_items = compute_legend_items(spec)
        if not spec.invariant_violations():
            return spec

    raise GenFail("invariants")


class EvacPlugin(Plugin):
    family: str = "evac"
    schema_version: str = SCHEMA_VERSION

    def knobs_model(self) -> type[BaseModel]:
        return EvacKnobs

    def sample_scene(self, base_seed: int, index: int, knobs: BaseModel) -> SceneSpecBase:
        ek = knobs if isinstance(knobs, EvacKnobs) else EvacKnobs(**knobs.model_dump())
        return sample_scene(base_seed, index, knobs=ek)

    def render(self, scene: SceneSpecBase, out_dir: Path) -> RenderResult:
        from evacfactory.families.evac.render.cad import render_cad

        assert isinstance(scene, SceneSpec)
        res = render_cad(scene, out_dir)
        return RenderResult(
            image_path=res.image_path,
            image_sha256=res.render_meta.image_sha256,
            render_meta=res.render_meta,
        )

    def skills(self) -> list[Skill]:
        from evacfactory.families.evac.sampler import TIER0_SKILLS

        return list(TIER0_SKILLS.values())

    def edits(self) -> Any:
        return None

    def oracle1(self, scene: Any, question: Question) -> Gold:
        from evacfactory.families.evac.sampler import TIER0_SKILLS

        skill = TIER0_SKILLS[question.skill_id]
        return skill.solve(scene, question)

    def oracle2_factory(self) -> Oracle2 | None:
        from evacfactory.verify.oracle2 import Oracle2Impl

        return Oracle2Impl()

    def conformance_fixtures(self) -> list[Path]:
        return []
