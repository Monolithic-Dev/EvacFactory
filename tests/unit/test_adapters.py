import asyncio
import json

import httpx
import pytest

from evacfactory.harness.adapters.anthropic import AdapterError, AnthropicAdapter
from evacfactory.harness.adapters.google import GoogleAdapter
from evacfactory.harness.adapters.openai import OpenAIAdapter


def test_anthropic_request_shape() -> None:
    seen: dict = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["headers"] = dict(req.headers)
        seen["body"] = json.loads(req.content)
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": '{"answer":"Exit A","confidence":0.9}'}],
                "usage": {"input_tokens": 100, "output_tokens": 12},
                "stop_reason": "end_turn",
            },
        )

    adp = AnthropicAdapter("claude-test", "sk-ant-secret", transport=httpx.MockTransport(handler))
    res = asyncio.run(
        adp.answer(system="sys", user_text="usr", image_png=b"png", max_tokens=100)
    )
    assert res.raw_text == '{"answer":"Exit A","confidence":0.9}'
    assert res.input_tokens == 100
    assert seen["headers"]["x-api-key"] == "sk-ant-secret"
    assert seen["body"]["messages"][0]["content"][0]["type"] == "image"


def test_openai_request_shape() -> None:
    seen: dict = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(req.content)
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"answer":"Yes"}'}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 80, "completion_tokens": 8},
            },
        )

    adp = OpenAIAdapter("gpt-test", "sk-openai-secret", transport=httpx.MockTransport(handler))
    res = asyncio.run(
        adp.answer(system="sys", user_text="usr", image_png=b"png", max_tokens=100)
    )
    assert res.raw_text == '{"answer":"Yes"}'
    assert res.output_tokens == 8
    assert seen["body"]["messages"][0]["role"] == "system"


def test_google_request_shape() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": '{"answer":"No"}'}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 5},
            },
        )

    adp = GoogleAdapter("gemini-test", "goog-secret", transport=httpx.MockTransport(handler))
    res = asyncio.run(
        adp.answer(system="sys", user_text="usr", image_png=b"png", max_tokens=100)
    )
    assert res.raw_text == '{"answer":"No"}'
    assert res.input_tokens == 50


def test_error_mapping_429_retriable() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="rate limited")

    adp = OpenAIAdapter("gpt-test", "sk-secret", transport=httpx.MockTransport(handler))
    with pytest.raises(AdapterError) as ei:
        asyncio.run(adp.answer(system="s", user_text="u", image_png=b"", max_tokens=10))
    assert ei.value.retriable is True
    assert ei.value.status == 429
