"""Plugin, Skill, Gate, and Oracle2 protocols plus family registry."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel

from evacfactory.core.schemas import (
    GateResult,
    Gold,
    Item,
    Question,
    RenderMeta,
    SceneSpecBase,
    Severity,
    SkillId,
)


@dataclass
class RenderResult:
    image_path: Path
    image_sha256: str
    render_meta: RenderMeta
    idbuf_path: Path | None = None


@dataclass
class GateContext:
    scene: Any | None = None
    item: Item | None = None
    render_meta: RenderMeta | None = None
    image_path: Path | None = None
    idbuf_path: Path | None = None
    flags_path: Path | None = None
    accepted_items: list[Item] = field(default_factory=list)
    accepted_scenes: dict[str, Any] = field(default_factory=dict)
    build_dir: Path | None = None


class Skill(Protocol):
    skill_id: SkillId | str

    def preconditions(self, scene: Any) -> list[str]: ...
    def build_question(self, scene: Any, rng: Any) -> Question: ...
    def solve(self, scene: Any, question: Question) -> Gold: ...
    def score(
        self, gold: Gold, pred: Any, scene: Any | None = None
    ) -> tuple[bool, float, Severity | None]: ...


class Gate(Protocol):
    gate_id: str
    level: Literal["scene", "item", "build"]

    def check(self, ctx: GateContext) -> GateResult: ...


class Oracle2(Protocol):
    def solve(
        self,
        idbuf: Any,
        flags: Any,
        render_meta: RenderMeta,
        question: Question,
    ) -> Any: ...


class Plugin(Protocol):
    family: str
    schema_version: str

    def knobs_model(self) -> type[BaseModel]: ...
    def sample_scene(self, base_seed: int, index: int, knobs: BaseModel) -> SceneSpecBase: ...
    def render(self, scene: SceneSpecBase, out_dir: Path) -> RenderResult: ...
    def skills(self) -> list[Skill]: ...
    def edits(self) -> Any: ...
    def oracle1(self, scene: Any, question: Question) -> Gold: ...
    def oracle2_factory(self) -> Oracle2 | None: ...
    def conformance_fixtures(self) -> list[Path]: ...


REGISTRY: dict[str, Callable[[], Plugin]] = {}


def get_plugin(family: str) -> Plugin:
    """Instantiate a registered family plugin by name."""
    if family not in REGISTRY:
        raise KeyError(f"Unknown plugin family: {family!r} (registered: {sorted(REGISTRY)})")
    return REGISTRY[family]()
