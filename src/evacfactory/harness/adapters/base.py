"""ModelAdapter protocol and AdapterResult schema (docs/api-spec.md §5)."""

from typing import Any, Protocol

from pydantic import BaseModel


class AdapterResult(BaseModel):
    raw_text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int
    finish_reason: str | None = None
    error: str | None = None


class ModelAdapter(Protocol):
    provider: str
    model_id: str

    async def answer(
        self,
        *,
        system: str,
        user_text: str,
        image_png: bytes,
        max_tokens: int,
        temperature: float = 0.0,
        json_schema: dict[str, Any] | None = None,
    ) -> AdapterResult: ...
