"""OpenAI Chat Completions API adapter using httpx."""

from __future__ import annotations

import base64
import time
from typing import Any

import httpx

from evacfactory.harness.adapters.anthropic import AdapterError, map_http_error
from evacfactory.harness.adapters.base import AdapterResult, ModelAdapter


class OpenAIAdapter(ModelAdapter):
    provider: str = "openai"

    def __init__(
        self,
        model_id: str,
        api_key: str,
        *,
        base_url: str = "https://api.openai.com/v1",
        image_detail: str = "high",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.model_id = model_id
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._image_detail = image_detail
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
        user_content: list[dict[str, Any]] = [{"type": "text", "text": user_text}]
        if image_png:
            b64 = base64.b64encode(image_png).decode("ascii")
            user_content.append(
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{b64}",
                        "detail": self._image_detail,
                    },
                }
            )

        payload: dict[str, Any] = {
            "model": self.model_id,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=60.0, transport=self._transport) as client:
                resp = await client.post(
                    f"{self._base_url}/chat/completions",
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
        choices = data.get("choices", [])
        raw_text = choices[0]["message"]["content"] if choices else ""
        finish = choices[0].get("finish_reason") if choices else None
        usage = data.get("usage", {})
        return AdapterResult(
            raw_text=raw_text or "",
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            latency_ms=latency_ms,
            finish_reason=finish,
            error=None,
        )
