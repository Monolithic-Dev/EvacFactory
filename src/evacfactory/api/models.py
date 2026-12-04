"""Pydantic request and response models for the EvacFactory HTTP API (docs/api-spec.md §2)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from evacfactory.core.schemas import (
    AnswerType,
    Band,
    Difficulty,
    Edit,
    Family,
    Item,
    Persona,
    Severity,
    SkillId,
    Style,
    Variant,
)


class PublicEvidence(BaseModel):
    """Evidence metadata exposed before gold is revealed (elements stripped)."""

    min_visibility: float


class PublicItem(BaseModel):
    """Public view of an Item with answer, answer_aux, oracle, evidence.elements, shortcut, twins stripped."""

    item_id: str
    group_id: str
    scene_id: str
    parent_scene_id: str | None = None
    build_id: str
    base_seed: int
    index: int
    family: Family = Family.EVAC
    skill_id: SkillId
    variant: Variant = Variant.ORIG
    persona: Persona = Persona.DEFAULT
    question_text: str
    answer_type: AnswerType
    options: list[str] | None = None
    image_path: str
    image_sha256: str
    idbuf_path: str
    overlay_path: str
    difficulty: Difficulty
    evidence: PublicEvidence
    severity_rule: str

    @classmethod
    def from_item(cls, item: Item) -> PublicItem:
        return cls(
            item_id=item.item_id,
            group_id=item.group_id,
            scene_id=item.scene_id,
            parent_scene_id=item.parent_scene_id,
            build_id=item.build_id,
            base_seed=item.base_seed,
            index=item.index,
            family=item.family,
            skill_id=item.skill_id,
            variant=item.variant,
            persona=item.persona,
            question_text=item.question_text,
            answer_type=item.answer_type,
            options=item.options,
            image_path=item.image_path,
            image_sha256=item.image_sha256,
            idbuf_path=item.idbuf_path,
            overlay_path=item.overlay_path,
            difficulty=item.difficulty,
            evidence=PublicEvidence(min_visibility=item.evidence.min_visibility),
            severity_rule=item.severity_rule,
        )


class CreateSceneRequest(BaseModel):
    seed: int | None = None
    skill_id: SkillId | None = None
    persona: Persona = Persona.DEFAULT
    band: Band = Band.MEDIUM
    style: Style = Style.CAD
    knobs: dict[str, Any] = Field(default_factory=dict)
    variants: list[Variant] = Field(
        default_factory=lambda: [
            Variant.ORIG,
            Variant.FLIP,
            Variant.DIST,
            Variant.ABL,
            Variant.ABL_CTRL,
        ]
    )


class CreateSceneResponse(BaseModel):
    scene_id: str
    group_id: str
    items: list[PublicItem]
    render_meta_url: str
    fallback: bool = False
    reason: str | None = None


class AskRequest(BaseModel):
    model_id: str
    prompt_variant: Literal["p1", "p2", "p3"] = "p1"
    mode: Literal["auto", "live", "replay"] = "auto"


class AskResult(BaseModel):
    item_id: str
    model_id: str
    prompt_variant: str
    source: str
    parsed: dict[str, Any] | None = None
    parse_ok: bool
    format_failure: bool
    correct: bool
    score_value: float
    severity: Severity | None = None
    failure_modes: list[str] = Field(default_factory=list)
    gold: Any
    latency_ms: int


class ScoreRequest(BaseModel):
    answer: Any


class ScoreResult(BaseModel):
    correct: bool
    score_value: float
    severity: Severity | None = None
    gold: Any
    failure_modes: list[str] = Field(default_factory=list)


class EditRequest(BaseModel):
    scene_id: str
    skill_id: SkillId | None = None
    persona: Persona = Persona.DEFAULT
    edit: Edit


class EditResponse(BaseModel):
    scene_id: str
    items: list[PublicItem]
    gold_changed: bool
    oracle_agree: bool


class ProofResponse(BaseModel):
    gates: dict[str, Any]
    oracle: dict[str, Any]
    shortcut: dict[str, Any] | None = None
    baselines: dict[str, Any] = Field(default_factory=dict)
    audit: dict[str, Any] = Field(default_factory=lambda: {"in_sample": False})


class HealthResponse(BaseModel):
    status: str
    mode: str
    version: str
    commit: str


class ModelInfo(BaseModel):
    model_id: str
    provider: str
    live: bool
    replay_items: int


class SkillBandRow(BaseModel):
    model_id: str
    skill_id: str
    band: str
    n: int
    acc: float
    ci: list[float]


class ResultsSummary(BaseModel):
    models: list[str]
    by_skill_band: list[SkillBandRow]
    gvs: dict[str, Any] = Field(default_factory=dict)
    safety: dict[str, Any] = Field(default_factory=dict)
