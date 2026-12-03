"""Prompt loading, formatting, and SHA-256 hashing."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from evacfactory.core.hashing import sha256_bytes
from evacfactory.core.schemas import AnswerType, Item


@dataclass(frozen=True)
class Prompts:
    system: str
    p1: str
    p2: str
    p3: str
    probe_graph: str

    def variant_text(self, variant: Literal["p1", "p2", "p3"]) -> str:
        return getattr(self, variant)


@dataclass(frozen=True)
class BuiltPrompt:
    system: str
    user_text: str
    system_sha: str
    user_sha: str


def load_prompts(prompts_dir: Path = Path("configs/prompts")) -> Prompts:
    """Load verbatim prompt templates from `prompts_dir`."""
    return Prompts(
        system=(prompts_dir / "system.txt").read_text(encoding="utf-8").strip(),
        p1=(prompts_dir / "p1.txt").read_text(encoding="utf-8").strip(),
        p2=(prompts_dir / "p2.txt").read_text(encoding="utf-8").strip(),
        p3=(prompts_dir / "p3.txt").read_text(encoding="utf-8").strip(),
        probe_graph=(prompts_dir / "probe_graph.txt").read_text(encoding="utf-8").strip(),
    )


def options_block(options: list[str] | None) -> str:
    """Format options list for choice/yes_no prompts."""
    if not options:
        return ""
    return "Options:\n" + "\n".join(f"- {opt}" for opt in options)


def answer_format_for(answer_type: AnswerType) -> str:
    """Return canonical JSON answer format instruction for `answer_type`."""
    if answer_type in (AnswerType.CHOICE, AnswerType.YES_NO):
        return '{"answer": "<one option, copied exactly>", "confidence": <number 0 to 1>}'
    if answer_type == AnswerType.NUMBER:
        return '{"answer": <number>, "confidence": <number 0 to 1>}'
    if answer_type == AnswerType.SET:
        return '{"answer": ["Room 3", "Store 2"], "confidence": <number 0 to 1>}'
    return '{"answer": ["Room 7", "Corridor C1", "Exit B"], "confidence": <number 0 to 1>}'


def build_prompt(
    item: Item,
    variant: Literal["p1", "p2", "p3"],
    prompts: Prompts | None = None,
    *,
    blind: bool = False,
) -> BuiltPrompt:
    """Render system + user prompt and compute their SHA-256 hashes."""
    p = prompts or load_prompts()
    tmpl = p.variant_text(variant)
    q_text = item.question_text
    if blind:
        q_text = "[No image is available for this item.] " + q_text
    user_text = tmpl.format(
        question_text=q_text,
        options_block=options_block(item.options),
        answer_format=answer_format_for(item.answer_type),
    ).strip()
    return BuiltPrompt(
        system=p.system,
        user_text=user_text,
        system_sha=sha256_bytes(p.system.encode("utf-8")),
        user_sha=sha256_bytes(user_text.encode("utf-8")),
    )
