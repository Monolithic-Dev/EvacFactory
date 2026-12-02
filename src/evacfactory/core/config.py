"""Configuration loaders with Pydantic validation and contextual ConfigError."""

from __future__ import annotations

from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel, Field, ValidationError, model_validator

from evacfactory.core.schemas import Style

_M = TypeVar("_M", bound=BaseModel)


class ConfigError(Exception):
    """Raised when a YAML configuration file is missing, malformed, or out of range."""

    def __init__(self, file: str | Path, key: str, message: str) -> None:
        self.file = str(file)
        self.key = key
        super().__init__(f"{self.file} [{self.key}]: {message}")


class KnobSpec(BaseModel):
    type: str
    default: Any
    tier: int | list[int] = 0
    min: float | int | None = None
    max: float | int | None = None
    choices: list[Any] | None = None

    @model_validator(mode="after")
    def _validate_range_and_default(self) -> KnobSpec:
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"min ({self.min}) > max ({self.max})")
        if (
            self.choices is not None
            and self.default != "sampled"
            and self.default not in self.choices
        ):
            raise ValueError(f"default {self.default!r} not in choices {self.choices!r}")
        if (
            self.min is not None
            and isinstance(self.default, (int, float))
            and not isinstance(self.default, bool)
            and self.default < self.min
        ):
            raise ValueError(f"default {self.default} < min {self.min}")
        if (
            self.max is not None
            and isinstance(self.default, (int, float))
            and not isinstance(self.default, bool)
            and self.default > self.max
        ):
            raise ValueError(f"default {self.default} > max {self.max}")
        return self


class KnobsConfig(BaseModel):
    knobs: dict[str, KnobSpec]


class ModelEntry(BaseModel):
    id: str
    provider: str
    api_model: str
    max_tokens: int = 400
    temperature: float = 0.0
    usd_per_mtok_in: float | None = None
    usd_per_mtok_out: float | None = None
    image_detail: str = "high"
    concurrency: int = 4
    rpm: int = 50


class ModelsConfig(BaseModel):
    models: list[ModelEntry] = Field(default_factory=list)


class SeverityRuleSpec(BaseModel):
    skills: list[str]
    critical: str | None = None
    major: str | None = None
    minor: str | None = None


class SeverityConfig(BaseModel):
    rules: dict[str, SeverityRuleSpec]


class LegendEntry(BaseModel):
    en: str
    hi: str = ""
    ta: str = ""


class LegendVocab(BaseModel):
    legend: dict[str, LegendEntry]
    room_prefixes: list[str] = Field(default_factory=list)
    supported_styles: list[Style] = Field(
        default_factory=lambda: [Style.CAD, Style.BLUEPRINT, Style.SKETCH, Style.POSTER]
    )


def _load_yaml(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        raise ConfigError(p, "<file>", "file does not exist")
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ConfigError(p, "<yaml>", str(exc)) from exc
    if not isinstance(raw, dict):
        raise ConfigError(p, "<root>", "expected a YAML mapping at top level")
    return raw


def _validate_model(model_cls: type[_M], raw: dict[str, Any], path: str | Path) -> _M:
    try:
        return model_cls.model_validate(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        loc = ".".join(str(part) for part in first.get("loc", ())) or "<root>"
        raise ConfigError(path, loc, first.get("msg", str(exc))) from exc


def load_knobs_config(path: str | Path) -> KnobsConfig:
    raw = _load_yaml(path)
    return _validate_model(KnobsConfig, raw, path)


def load_models_config(path: str | Path) -> ModelsConfig:
    raw = _load_yaml(path)
    return _validate_model(ModelsConfig, raw, path)


def load_severity(path: str | Path) -> SeverityConfig:
    raw = _load_yaml(path)
    return _validate_model(SeverityConfig, raw, path)


def load_legend_vocab(path: str | Path) -> LegendVocab:
    raw = _load_yaml(path)
    return _validate_model(LegendVocab, raw, path)
