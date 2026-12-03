"""Cost estimation and runtime budget guard (exit code 3 on overrun)."""

from __future__ import annotations

from dataclasses import dataclass

from evacfactory.core.config import ModelEntry


class BudgetExceeded(Exception):
    """Raised when running USD cost reaches or exceeds max_usd."""

    def __init__(self, spent_usd: float, max_usd: float) -> None:
        self.spent_usd = spent_usd
        self.max_usd = max_usd
        super().__init__(f"Budget exceeded: ${spent_usd:.4f} >= ${max_usd:.4f}")


@dataclass(frozen=True)
class Estimate:
    calls: int
    usd: float | None
    tokens: int


def call_cost_usd(
    in_tokens: int | None,
    out_tokens: int | None,
    model_cfg: ModelEntry,
) -> float | None:
    """Compute USD cost for one call, or None if pricing is unknown."""
    if model_cfg.usd_per_mtok_in is None or model_cfg.usd_per_mtok_out is None:
        return None
    itok = in_tokens or 0
    otok = out_tokens or 0
    return (itok / 1_000_000.0) * model_cfg.usd_per_mtok_in + (
        otok / 1_000_000.0
    ) * model_cfg.usd_per_mtok_out


class BudgetGuard:
    """Tracks cumulative USD spend and enforces `max_usd`."""

    def __init__(self, max_usd: float | None = None) -> None:
        self.max_usd = max_usd
        self.spent_usd: float = 0.0
        self.total_in_tokens: int = 0
        self.total_out_tokens: int = 0

    @staticmethod
    def estimate(
        n_items: int,
        model_cfg: ModelEntry,
        avg_in_tokens: int = 2200,
        avg_out_tokens: int = 250,
    ) -> Estimate:
        tokens = n_items * (avg_in_tokens + avg_out_tokens)
        if model_cfg.usd_per_mtok_in is None or model_cfg.usd_per_mtok_out is None:
            return Estimate(calls=n_items, usd=None, tokens=tokens)
        per_call = (avg_in_tokens / 1_000_000.0) * model_cfg.usd_per_mtok_in + (
            avg_out_tokens / 1_000_000.0
        ) * model_cfg.usd_per_mtok_out
        return Estimate(calls=n_items, usd=round(n_items * per_call, 4), tokens=tokens)

    def exceeded(self) -> bool:
        return self.max_usd is not None and self.spent_usd >= self.max_usd

    def check(self) -> None:
        if self.exceeded() and self.max_usd is not None:
            raise BudgetExceeded(self.spent_usd, self.max_usd)

    def record(
        self,
        in_tokens: int | None,
        out_tokens: int | None,
        model_cfg: ModelEntry,
    ) -> float | None:
        self.total_in_tokens += in_tokens or 0
        self.total_out_tokens += out_tokens or 0
        cost = call_cost_usd(in_tokens, out_tokens, model_cfg)
        if cost is not None:
            self.spent_usd += cost
        return cost
