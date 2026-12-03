"""Adapter registry and credential resolution."""

from __future__ import annotations

import os

from evacfactory.core.config import ModelEntry
from evacfactory.core.schemas import Item
from evacfactory.harness.adapters.anthropic import AnthropicAdapter
from evacfactory.harness.adapters.base import ModelAdapter
from evacfactory.harness.adapters.google import GoogleAdapter
from evacfactory.harness.adapters.mock import MockAdapter, MockProfile
from evacfactory.harness.adapters.openai import OpenAIAdapter
from evacfactory.harness.adapters.openai_compat import OpenAICompatAdapter


class MissingCredentials(Exception):
    """Raised when a required provider API key environment variable is empty."""

    def __init__(self, provider: str, env_var: str) -> None:
        self.provider = provider
        self.env_var = env_var
        super().__init__(f"Missing credentials for provider {provider!r}: set {env_var}")


def build_adapter(
    model_cfg: ModelEntry,
    *,
    item_lookup: dict[str, Item] | None = None,
) -> ModelAdapter:
    """Instantiate a ModelAdapter from `model_cfg` and environment variables."""
    prov = model_cfg.provider.lower()
    if prov == "mock":
        prof: MockProfile = "perfect"
        if model_cfg.api_model in ("perfect", "euclid", "first_option", "random", "abstainer"):
            prof = model_cfg.api_model  # type: ignore[assignment]
        return MockAdapter(model_id=model_cfg.id, profile=prof, item_lookup=item_lookup)

    if prov == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        if not key:
            raise MissingCredentials("anthropic", "ANTHROPIC_API_KEY")
        return AnthropicAdapter(model_cfg.api_model, key)

    if prov == "openai":
        key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not key:
            raise MissingCredentials("openai", "OPENAI_API_KEY")
        return OpenAIAdapter(model_cfg.api_model, key, image_detail=model_cfg.image_detail)

    if prov == "google":
        key = os.environ.get("GOOGLE_API_KEY", "").strip()
        if not key:
            raise MissingCredentials("google", "GOOGLE_API_KEY")
        return GoogleAdapter(model_cfg.api_model, key)

    if prov == "openai_compat":
        base_url = os.environ.get("OPENAI_COMPAT_BASE_URL", "").strip()
        if not base_url:
            raise MissingCredentials("openai_compat", "OPENAI_COMPAT_BASE_URL")
        key = os.environ.get("OPENAI_COMPAT_API_KEY", "EMPTY").strip() or "EMPTY"
        return OpenAICompatAdapter(
            model_cfg.api_model,
            key,
            base_url=base_url,
            image_detail=model_cfg.image_detail,
        )

    raise ValueError(f"Unknown model provider: {model_cfg.provider!r}")
