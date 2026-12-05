"""Configuration and enforcement helpers for paper-trading order notional limits.

Limits are local simulation guardrails only; they are never brokerage risk controls.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

DEFAULT_MAX_ORDER_NOTIONAL = Decimal("100000.00")
DEFAULT_MAX_POSITION_NOTIONAL = Decimal("250000.00")
MAX_CONFIGURED_NOTIONAL = Decimal("1000000000000.00")
CENT = Decimal("0.01")


def _resolve_limit(raw: str | None, setting: str, default: Decimal) -> Decimal | None:
    """Parse one simulator notional limit. Unset means default; zero disables."""
    if raw is None or not raw.strip():
        return default
    try:
        value = Decimal(raw.strip())
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"{setting} must be a finite decimal.") from None
    if not value.is_finite() or value < 0 or value > MAX_CONFIGURED_NOTIONAL:
        raise ValueError(f"{setting} must be between 0 and 1000000000000 INR.")
    if value == 0:
        return None
    rounded = value.quantize(CENT, rounding=ROUND_HALF_UP)
    if rounded == 0:
        raise ValueError(f"{setting} must be at least 0.01 INR or 0 to disable.")
    return rounded


def resolve_max_order_notional(raw: str | None) -> Decimal | None:
    return _resolve_limit(raw, "FINAI_PAPER_MAX_ORDER_NOTIONAL", DEFAULT_MAX_ORDER_NOTIONAL)


def resolve_max_position_notional(raw: str | None) -> Decimal | None:
    return _resolve_limit(raw, "FINAI_PAPER_MAX_POSITION_NOTIONAL", DEFAULT_MAX_POSITION_NOTIONAL)


def format_limit(limit: Decimal | None) -> str | None:
    """Format a configured limit as a fixed two-decimal INR string."""
    return None if limit is None else format(limit.quantize(CENT), "f")
