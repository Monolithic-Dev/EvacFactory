"""Anthropic Messages API adapter using httpx."""

from __future__ import annotations

import base64
import time
from typing import Any

import httpx

from evacfactory.harness.adapters.base import AdapterResult, ModelAdapter


class AdapterError(Exception):
    """Typed provider error carrying HTTP status and retriability."""

    def __init__(self, kind: str, status: int | None, retriable: bool, message: str = "") -> None:
        self.kind = kind
        self.status = status
        self.retriable = retriable
        super().__init__(message or f"{kind} (status={status}, retriable={retriable})")


def map_http_error(status: int, body: str = "") -> AdapterError:
    if status == 429:
        return AdapterError("rate_limit", 429, True, f"HTTP 429: {body[:200]}")
    if status >= 500:
        return AdapterError("server_error", status, True, f"HTTP {status}: {body[:200]}")
    return AdapterError("client_error", status, False, f"HTTP {status}: {body[:200]}")


class AnthropicAdapter(ModelAdapter):
    provider: str = "anthropic"

    def __init__(
        self,
        model_id: str,
        api_key: str,
        *,
        base_url: str = "https://api.anthropic.com",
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
        content: list[dict[str, Any]] = []
        if image_png:
            b64 = base64.b64encode(image_png).decode("ascii")
            content.append(
                {
                    "type": "image",
                    "source": {"type": "base64", "media_type": "image/png", "data": b64},
                }
            )
        content.append({"type": "text", "text": user_text})

        payload: dict[str, Any] = {
            "model": self.model_id,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "system": system,
            "messages": [{"role": "user", "content": content}],
        }
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=60.0, transport=self._transport) as client:
                resp = await client.post(
                    f"{self._base_url}/v1/messages",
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
        blocks = data.get("content", [])
        raw_text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        usage = data.get("usage", {})
        return AdapterResult(
            raw_text=raw_text,
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            latency_ms=latency_ms,
            finish_reason=data.get("stop_reason"),
            error=None,
        )
