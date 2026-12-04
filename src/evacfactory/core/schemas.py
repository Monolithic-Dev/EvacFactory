"""Canonical Pydantic v2 schemas and enums for EvacFactory (schema_version 1.0)."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from evacfactory.core.constants import ANS_CBD, ANS_NO_EXIT, DEFAULT_RES, ID_REGEX
from evacfactory.core.version import SCHEMA_VERSION


class Family(StrEnum):
    EVAC = "evac"
    GAUGE = "gauge"


class Variant(StrEnum):
    ORIG = "orig"
    FLIP = "flip"
    DIST = "dist"
    ABL = "abl"
    ABL_CTRL = "abl_ctrl"


class Persona(StrEnum):
    DEFAULT = "default"
    WHEELCHAIR = "wheelchair"


class AnswerType(StrEnum):
    CHOICE = "choice"
    YES_NO = "yes_no"
    NUMBER = "number"
    SET = "set"
    ROUTE = "route"


class Band(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class Style(StrEnum):
    CAD = "cad"
    BLUEPRINT = "blueprint"
    SKETCH = "sketch"
    POSTER = "poster"


class Severity(StrEnum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"


class RoomKind(StrEnum):
    ROOM = "room"
    CORRIDOR = "corridor"
    LOBBY = "lobby"
    STAIR = "stair"
    LIFT = "lift"


class MarkerKind(StrEnum):
    YOU_ARE_HERE = "you_are_here"
    EXTINGUISHER = "extinguisher"
    ASSEMBLY_POINT = "assembly_point"


class SkillId(StrEnum):
    SK01_REACHABILITY = "sk01_reachability"
    SK02_NEAREST_EXIT = "sk02_nearest_exit"
    SK03_DISTANCE = "sk03_distance"
    SK04_CUTOFF_SET = "sk04_cutoff_set"
    SK05_BOTTLENECK = "sk05_bottleneck"
    SK06_PERSONA_ROUTE = "sk06_persona_route"
    SK07_HAZARD_ROUTE = "sk07_hazard_route"
    SK08_ORIENTATION = "sk08_orientation"
    SK09_LEGEND_COUNT = "sk09_legend_count"
    SK10_COUNTERFACTUAL = "sk10_counterfactual"
    SK11_SECOND_NEAREST = "sk11_second_nearest"
    SK12_ROUTE_VERIFY = "sk12_route_verify"


SKILL_ANSWER_TYPE: dict[SkillId, AnswerType] = {
    SkillId.SK01_REACHABILITY: AnswerType.YES_NO,
    SkillId.SK02_NEAREST_EXIT: AnswerType.CHOICE,
    SkillId.SK03_DISTANCE: AnswerType.NUMBER,
    SkillId.SK04_CUTOFF_SET: AnswerType.SET,
    SkillId.SK05_BOTTLENECK: AnswerType.CHOICE,
    SkillId.SK06_PERSONA_ROUTE: AnswerType.CHOICE,
    SkillId.SK07_HAZARD_ROUTE: AnswerType.CHOICE,
    SkillId.SK08_ORIENTATION: AnswerType.CHOICE,
    SkillId.SK09_LEGEND_COUNT: AnswerType.NUMBER,
    SkillId.SK10_COUNTERFACTUAL: AnswerType.CHOICE,
    SkillId.SK11_SECOND_NEAREST: AnswerType.CHOICE,
    SkillId.SK12_ROUTE_VERIFY: AnswerType.ROUTE,
}

EXIT_CHOICE_SKILLS: frozenset[SkillId] = frozenset(
    {
        SkillId.SK02_NEAREST_EXIT,
        SkillId.SK06_PERSONA_ROUTE,
        SkillId.SK07_HAZARD_ROUTE,
        SkillId.SK10_COUNTERFACTUAL,
        SkillId.SK11_SECOND_NEAREST,
    }
)


# ---------------------------------------------------------------------------
# SceneSpec & components (docs/generator-spec.md §2-§3)
# ---------------------------------------------------------------------------


class Knobs(BaseModel):
    n_rooms: int = 14
    archetype: str = "double_loaded"
    n_exits: int = 3
    loop_density: float = 0.3
    n_blocked: int = 1
    n_hazards: int = 0
    n_stairs: int = 0
    lift: bool = False
    n_extinguishers: int = 0
    north_deg: int = 0
    clutter: int = 1
    label_density: int = 1
    style: Style = Style.CAD
    resolution_long_side: int = DEFAULT_RES
    degradation: int = 0
    label_lang: str = "en"
    legend: bool = True
    scale_bar: bool = True


class Grid(BaseModel):
    cell_m: float = 0.5
    width: int
    height: int


class Wall(BaseModel):
    orient: Literal["h", "v"]
    line: int
    t0: int
    t1: int


class Room(BaseModel):
    id: str
    kind: RoomKind
    x0: int
    y0: int
    x1: int
    y1: int
    label: str
    hazard: Literal["fire"] | None = None


class Door(BaseModel):
    id: str
    a: str
    b: str
    wall: Wall
    kind: Literal["single", "double", "opening"] = "single"
    swing: Literal["a_side", "b_side", "none"] = "a_side"
    blocked: bool = False
    exit_label: str | None = None
    step_free: bool = True


class Marker(BaseModel):
    id: str
    kind: MarkerKind
    room_id: str
    x: float
    y: float


class Edit(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    type: Literal[
        "toggle_blocked",
        "set_step_free",
        "move_hazard",
        "add_hazard",
        "rotate_north",
        "add_marker",
        "remove_marker",
        "shuffle_clutter",
        "restyle_labels",
        "toggle_irrelevant_door",
    ]
    target_id: str | None = None
    from_val: Any = Field(default=None, alias="from")
    to_val: Any = Field(default=None, alias="to")


class Patch(BaseModel):
    element_id: str
    margin_cells: int = 2


class RenderConfig(BaseModel):
    style: Style = Style.CAD
    resolution_long_side: int = DEFAULT_RES
    degradation: int = 0
    label_lang: str = "en"


class SceneSpecBase(BaseModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    scene_id: str = Field(pattern=ID_REGEX)


class SceneSpec(SceneSpecBase):
    parent_scene_id: str | None = None
    variant: Variant = Variant.ORIG
    edit: Edit | None = None
    patch: Patch | None = None
    seed: int
    base_seed: int
    index: int
    config_hash: str
    knobs: Knobs
    grid: Grid
    north_deg: Literal[0, 90, 180, 270] = 0
    rooms: list[Room]
    doors: list[Door]
    markers: list[Marker]
    legend_items: list[str] = Field(default_factory=list)
    render: RenderConfig = Field(default_factory=RenderConfig)
    tier: int = 0
    audited: bool = True

    def invariant_violations(self) -> list[str]:
        """Check the six SceneSpec invariants from docs/generator-spec.md §2."""
        violations: list[str] = []
        w, h = self.grid.width, self.grid.height
        if w <= 0 or h <= 0:
            return ["grid dimensions must be positive"]

        # 1. Rooms tile the footprint [0, W) x [0, H) with no overlaps or gaps.
        occ = np.zeros((h, w), dtype=np.int32)
        room_map: dict[str, Room] = {}
        for r in self.rooms:
            room_map[r.id] = r
            if r.x0 < 0 or r.y0 < 0 or r.x1 > w or r.y1 > h or r.x0 >= r.x1 or r.y0 >= r.y1:
                violations.append(f"room {r.id} has invalid bounds ({r.x0},{r.y0},{r.x1},{r.y1})")
                continue
            occ[r.y0 : r.y1, r.x0 : r.x1] += 1

        if np.any(occ == 0):
            violations.append("rooms do not cover entire footprint")
        if np.any(occ > 1):
            violations.append("rooms overlap")

        # 2. Doors lie on shared boundary of a and b (or perimeter for OUT) with >=1 cell margin.
        for d in self.doors:
            ra = room_map.get(d.a)
            if ra is None:
                violations.append(f"door {d.id} references unknown room a={d.a}")
                continue
            if d.wall.t1 <= d.wall.t0:
                violations.append(f"door {d.id} has non-positive span")
                continue

            if d.b == "OUT":
                on_perim = _door_on_perimeter(d.wall, ra, w, h)
                if not on_perim:
                    violations.append(f"exit door {d.id} not on perimeter of {d.a} with >=1 margin")
            else:
                rb = room_map.get(d.b)
                if rb is None:
                    violations.append(f"door {d.id} references unknown room b={d.b}")
                    continue
                if not _door_on_shared_wall(d.wall, ra, rb):
                    violations.append(
                        f"door {d.id} not on shared wall of {d.a} and {d.b} with >=1 margin"
                    )

        # 3. Room labels unique; exit labels unique.
        room_labels = [r.label for r in self.rooms]
        if len(room_labels) != len(set(room_labels)):
            violations.append("duplicate room labels")
        exit_labels = [d.exit_label for d in self.doors if d.b == "OUT"]
        if any(lbl is None for lbl in exit_labels):
            violations.append("exit door missing exit_label")
        non_null_exits = [lbl for lbl in exit_labels if lbl is not None]
        if len(non_null_exits) != len(set(non_null_exits)):
            violations.append("duplicate exit labels")

        # 4. >=1 exit; exactly one you_are_here marker in eligible room >=2 cells from walls.
        exits = [d for d in self.doors if d.b == "OUT"]
        if len(exits) < 1:
            violations.append("scene must have at least 1 exit")

        start_markers = [m for m in self.markers if m.kind == MarkerKind.YOU_ARE_HERE]
        start_room_id: str | None = None
        if len(start_markers) != 1:
            violations.append(f"expected exactly 1 you_are_here marker, found {len(start_markers)}")
        else:
            sm = start_markers[0]
            sr = room_map.get(sm.room_id)
            if sr is None:
                violations.append(f"you_are_here marker references unknown room {sm.room_id}")
            else:
                start_room_id = sr.id
                if sr.kind in (RoomKind.LIFT, RoomKind.STAIR) or sr.hazard is not None:
                    violations.append(f"you_are_here marker in ineligible room {sr.id}")
                if sm.x < sr.x0 + 2 or sm.x > sr.x1 - 2 or sm.y < sr.y0 + 2 or sm.y > sr.y1 - 2:
                    violations.append(f"you_are_here marker too close to wall in {sr.id}")

        # 5. Hazard only on room or lobby, never on start-marker room.
        for r in self.rooms:
            if r.hazard is not None:
                if r.kind not in (RoomKind.ROOM, RoomKind.LOBBY):
                    violations.append(f"hazard on disallowed room kind {r.kind} ({r.id})")
                if start_room_id is not None and r.id == start_room_id:
                    violations.append(f"hazard on start-marker room {r.id}")

        # 6. Every non-corridor room has >=1 door.
        rooms_with_doors: set[str] = set()
        for d in self.doors:
            rooms_with_doors.add(d.a)
            if d.b != "OUT":
                rooms_with_doors.add(d.b)
        for r in self.rooms:
            if r.kind != RoomKind.CORRIDOR and r.id not in rooms_with_doors:
                violations.append(f"non-corridor room {r.id} has no doors")

        return violations


def _door_on_perimeter(wall: Wall, r: Room, w: int, h: int) -> bool:
    if wall.orient == "v":
        if wall.line not in (0, w):
            return False
        if wall.line == 0 and r.x0 != 0:
            return False
        if wall.line == w and r.x1 != w:
            return False
        return wall.t0 >= r.y0 + 1 and wall.t1 <= r.y1 - 1
    else:
        if wall.line not in (0, h):
            return False
        if wall.line == 0 and r.y0 != 0:
            return False
        if wall.line == h and r.y1 != h:
            return False
        return wall.t0 >= r.x0 + 1 and wall.t1 <= r.x1 - 1


def _door_on_shared_wall(wall: Wall, ra: Room, rb: Room) -> bool:
    if wall.orient == "v":
        touches = (ra.x1 == wall.line and rb.x0 == wall.line) or (
            rb.x1 == wall.line and ra.x0 == wall.line
        )
        if not touches:
            return False
        seg_t0 = max(ra.y0, rb.y0)
        seg_t1 = min(ra.y1, rb.y1)
        return seg_t1 > seg_t0 and wall.t0 >= seg_t0 + 1 and wall.t1 <= seg_t1 - 1
    else:
        touches = (ra.y1 == wall.line and rb.y0 == wall.line) or (
            rb.y1 == wall.line and ra.y0 == wall.line
        )
        if not touches:
            return False
        seg_t0 = max(ra.x0, rb.x0)
        seg_t1 = min(ra.x1, rb.x1)
        return seg_t1 > seg_t0 and wall.t0 >= seg_t0 + 1 and wall.t1 <= seg_t1 - 1


# ---------------------------------------------------------------------------
# Item & sub-records (docs/data-model.md §3, §6)
# ---------------------------------------------------------------------------


class Evidence(BaseModel):
    elements: list[str] = Field(default_factory=list)
    min_visibility: float = 1.0


class OracleResult(BaseModel):
    o1_answer: Any
    o2_answer: Any = None
    agree: bool = True
    o1_version: str = ""
    o2_version: str = ""
    o2_status: str = "not_implemented"


class Shortcut(BaseModel):
    euclid_nearest: str | None = None
    euclid_differs: bool | None = None
    first_option: str | None = None
    last_option: str | None = None
    majority_class: str | None = None


class Difficulty(BaseModel):
    score: float
    band: Band
    knobs: dict[str, Any] = Field(default_factory=dict)


class Question(BaseModel):
    skill_id: SkillId | str
    persona: Persona = Persona.DEFAULT
    question_text: str
    answer_type: AnswerType
    options: list[str] | None = None


class Gold(BaseModel):
    answer: Any
    answer_aux: dict[str, Any] = Field(default_factory=dict)
    evidence: Evidence = Field(default_factory=Evidence)


class GateResult(BaseModel):
    gate: str
    passed: bool
    value: float | dict[str, Any] | None = None
    threshold: float | None = None
    reason_code: str | None = None
    detail: dict[str, Any] | None = None


class Item(BaseModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    item_id: str = Field(pattern=ID_REGEX)
    group_id: str = Field(pattern=ID_REGEX)
    scene_id: str = Field(pattern=ID_REGEX)
    parent_scene_id: str | None = None
    build_id: str
    base_seed: int
    index: int
    family: Family = Family.EVAC
    skill_id: SkillId | str
    variant: Variant = Variant.ORIG
    persona: Persona = Persona.DEFAULT
    question_text: str
    answer_type: AnswerType
    options: list[str] | None = None
    answer: Any
    answer_aux: dict[str, Any] = Field(default_factory=dict)
    image_path: str
    image_sha256: str
    idbuf_path: str
    overlay_path: str
    difficulty: Difficulty
    evidence: Evidence
    oracle: OracleResult
    gates: dict[str, GateResult] = Field(default_factory=dict)
    shortcut: Shortcut = Field(default_factory=Shortcut)
    severity_rule: str
    twins: dict[str, str | None] = Field(default_factory=dict)
    variants_missing: list[str] = Field(default_factory=list)
    tier: int = 0
    audited: bool = True
    generator_version: str = ""
    render_version: str = ""

    @field_validator("skill_id", mode="before")
    @classmethod
    def _coerce_skill_id(cls, v: Any) -> Any:
        if isinstance(v, str) and not isinstance(v, SkillId):
            try:
                return SkillId(v)
            except ValueError:
                return v
        return v

    @model_validator(mode="after")
    def _validate_item_rules(self) -> Item:
        # Rule 3: answer_type matches skill's declared type (evac SkillId)
        if isinstance(self.skill_id, SkillId):
            expected_type = SKILL_ANSWER_TYPE[self.skill_id]
            if self.answer_type != expected_type:
                raise ValueError(
                    f"answer_type {self.answer_type} does not match {self.skill_id} ({expected_type})"
                )

        # Rule 2: options rules for choice / yes_no
        if self.answer_type in (AnswerType.CHOICE, AnswerType.YES_NO):
            if not self.options:
                raise ValueError("options must be non-empty for choice/yes_no items")
            if self.answer not in self.options:
                raise ValueError(f"answer {self.answer!r} must be present in options")
            if ANS_CBD not in self.options:
                raise ValueError(f"options must include {ANS_CBD!r}")
            is_exit_skill = self.skill_id in EXIT_CHOICE_SKILLS
            has_no_exit = ANS_NO_EXIT in self.options
            if is_exit_skill and not has_no_exit:
                raise ValueError(
                    f"options for exit-choice skill {self.skill_id} must include {ANS_NO_EXIT!r}"
                )
            if not is_exit_skill and has_no_exit:
                raise ValueError(
                    f"options for non-exit skill {self.skill_id} must not include {ANS_NO_EXIT!r}"
                )

        # Rule 4: abl => answer == ANS_CBD
        if self.variant == Variant.ABL and self.answer != ANS_CBD:
            raise ValueError(f"abl variant requires answer == {ANS_CBD!r}")

        # Rule 6: audited flag rule
        knobs = self.difficulty.knobs
        if knobs:
            expected_audited = not (
                knobs.get("degradation") == 3
                or knobs.get("label_lang", "en") != "en"
                or knobs.get("style") == Style.POSTER
            )
            if self.audited != expected_audited:
                raise ValueError(
                    f"audited={self.audited} violates rule 6 (expected {expected_audited})"
                )

        return self


# ---------------------------------------------------------------------------
# Run, RenderMeta, Manifest, Rejection (docs/data-model.md & generator-spec.md)
# ---------------------------------------------------------------------------


class Response(BaseModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    run_id: str
    item_id: str
    model_id: str
    provider: str
    prompt_variant: Literal["p1", "p2", "p3"]
    cache_key: str
    raw_text: str
    parsed: dict[str, Any] | None = None
    parse_ok: bool
    format_failure: bool
    latency_ms: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    retries: int = 0
    error: str | None = None
    ts: str
    source: Literal["live", "cache", "replay"]


class Score(BaseModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    run_id: str
    item_id: str
    model_id: str
    prompt_variant: Literal["p1", "p2", "p3"]
    correct: bool
    score_value: float
    severity: Severity | None = None
    failure_modes: list[str] = Field(default_factory=list)
    abstained: bool = False
    confidence: float | None = None
    skill_id: SkillId | str
    variant: Variant
    band: Band
    persona: Persona
    group_id: str


class ProbeResult(BaseModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    run_id: str
    item_id: str
    model_id: str
    pred_edges: list[list[str]] = Field(default_factory=list)
    pred_blocked: list[list[str]] = Field(default_factory=list)
    pred_exits: list[dict[str, Any]] = Field(default_factory=list)
    edge_f1: float
    blocked_f1: float
    exit_f1: float
    graph_exact: bool


class Rejection(BaseModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    record_id: str
    gate: str
    reason_code: str
    value: Any = None
    ts: str


class Manifest(BaseModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    build_id: str
    config_hash: str
    files: dict[str, str] = Field(default_factory=dict)


class RenderElement(BaseModel):
    id: str
    kind: str
    bbox_px: list[int]
    visible_frac: float | None = None


class LabelBox(BaseModel):
    element_id: str
    text: str
    bbox_px: list[int]


class RenderMeta(BaseModel):
    schema_version: Literal["1.0"] = SCHEMA_VERSION
    scene_id: str
    variant: Variant = Variant.ORIG
    image_sha256: str
    width_px: int
    height_px: int
    px_per_cell: float
    plan_origin_px: list[int]
    elements: list[RenderElement] = Field(default_factory=list)
    label_boxes: list[LabelBox] = Field(default_factory=list)
    clutter_boxes: list[list[int]] = Field(default_factory=list)
    legend_items: list[str] = Field(default_factory=list)
    patch: dict[str, Any] | None = None
    degradation: dict[str, Any] = Field(default_factory=lambda: {"level": 0, "params": {}})
    style: Style = Style.CAD
    render_version: str = "1.0"
