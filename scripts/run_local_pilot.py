"""Run the pinned SmolVLM pilot against an already running local llama.cpp server."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

import httpx

from evacfactory.core.config import ModelEntry, ModelsConfig
from evacfactory.harness.adapters.openai_compat import OpenAICompatAdapter
from evacfactory.harness.runner import run_eval

MODEL = "smolvlm-500m-instruct-q8_0"
BASE_URL = "http://127.0.0.1:8107/v1"


class StructuredTransport(httpx.AsyncBaseTransport):
    """Place the image first and constrain the response to a JSON answer."""

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        payload = json.loads(await request.aread())
        for message in payload["messages"]:
            if isinstance(message["content"], list):
                message["content"].sort(key=lambda part: part["type"] != "image_url")
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "benchmark_answer",
                "schema": {
                    "type": "object",
                    "properties": {"answer": {"type": ["string", "number", "array"]}},
                    "required": ["answer"],
                    "additionalProperties": False,
                },
            },
        }
        async with httpx.AsyncClient(timeout=60) as client:
            return await client.post(request.url, json=payload)


async def run(build: Path, *, structured: bool, run_id: str, resume: bool) -> None:
    model_id = f"{MODEL}-structured" if structured else MODEL
    config = ModelEntry(
        id=model_id,
        provider="openai_compat",
        api_model=MODEL,
        temperature=0,
        max_tokens=96,
        concurrency=1,
        rpm=180,
        usd_per_mtok_in=0,
        usd_per_mtok_out=0,
    )
    adapter = OpenAICompatAdapter(
        MODEL, base_url=BASE_URL, transport=StructuredTransport() if structured else None
    )
    cache_namespace = "smolvlm-b12977-q8-72e9860"
    if structured:
        cache_namespace += "-image-first-json"
    summary = await run_eval(
        build,
        [model_id],
        sample=12 if structured else 0,
        seed=7,
        run_id=run_id,
        models_config=ModelsConfig(models=[config]),
        resume=resume,
        cache_ns=cache_namespace,
        adapters={model_id: adapter},
    )
    print(summary)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, default=Path("data/builds/pilot-tier1"))
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--structured", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.build, structured=args.structured, run_id=args.run_id, resume=args.resume))


if __name__ == "__main__":
    main()
