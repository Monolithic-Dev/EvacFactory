"""OpenAI-compatible adapter (OpenRouter, vLLM, Ollama)."""

from __future__ import annotations

import httpx

from evacfactory.harness.adapters.openai import OpenAIAdapter


class OpenAICompatAdapter(OpenAIAdapter):
    provider: str = "openai_compat"

    def __init__(
        self,
        model_id: str,
        api_key: str = "EMPTY",
        *,
        base_url: str = "http://localhost:8000/v1",
        image_detail: str = "high",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(
            model_id=model_id,
            api_key=api_key,
            base_url=base_url,
            image_detail=image_detail,
            transport=transport,
        )
