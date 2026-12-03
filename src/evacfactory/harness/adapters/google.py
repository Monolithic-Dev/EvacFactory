"""Google Gemini generateContent API adapter using httpx."""

from __future__ import annotations

import base64
import time
from typing import Any

import httpx

from evacfactory.harness.adapters.anthropic import AdapterError, map_http_error
from evacfactory.harness.adapters.base import AdapterResult, ModelAdapter


class GoogleAdapter(ModelAdapter):
    provider: str = "google"

    def __init__(
        self,
        model_id: str,
        api_key: str,
        *,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.model_id = model_id
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._transport = transport

    async def answer(
        self,
        *,
        system: str,
        user_text: str,
        image_png: bytes,
        max_tokens: int,
        temperature: float = 0.0,
        json_schema: dict[str, Any] | None = None,
    ) -> AdapterResult:
        _ = json_schema
        parts: list[dict[str, Any]] = [{"text": user_text}]
        if image_png:
            b64 = base64.b64encode(image_png).decode("ascii")
            parts.append({"inline_data": {"mime_type": "image/png", "data": b64}})

        payload: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": temperature,
            },
        }
        headers = {
            "x-goog-api-key": self._api_key,
            "Content-Type": "application/json",
        }

        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=60.0, transport=self._transport) as client:
                resp = await client.post(
                    f"{self._base_url}/models/{self.model_id}:generateContent",
                    json=payload,
                    headers=headers,
                )
        except httpx.TimeoutException as exc:
            raise AdapterError("timeout", None, True, str(exc)) from exc
        except httpx.HTTPError as exc:
            raise AdapterError("network_error", None, True, str(exc)) from exc

        latency_ms = int((time.monotonic() - t0) * 1000)
        if resp.status_code >= 400:
            raise map_http_error(resp.status_code, resp.text)

        data = resp.json()
        cands = data.get("candidates", [])
        raw_text = ""
        finish = None
        if cands:
            c_parts = cands[0].get("content", {}).get("parts", [])
            raw_text = "".join(p.get("text", "") for p in c_parts)
            finish = cands[0].get("finishReason")
        usage = data.get("usageMetadata", {})
        return AdapterResult(
            raw_text=raw_text,
            input_tokens=usage.get("promptTokenCount"),
            output_tokens=usage.get("candidatesTokenCount"),
            latency_ms=latency_ms,
            finish_reason=finish,
            error=None,
        )
