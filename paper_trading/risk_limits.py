"""Configuration and enforcement helpers for paper-trading order notional limits.

Limits are local simulation guardrails only; they are never brokerage risk controls.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

DEFAULT_MAX_ORDER_NOTIONAL = Decimal("100000.00")
DEFAULT_MAX_POSITION_NOTIONAL = Decimal("250000.00")
MAX_CONFIGURED_NOTIONAL = Decimal("1000000000000.00")
CENT = Decimal("0.01")
_MAX_RAW_LENGTH = 64
_MAX_DIGITS = 40
_MAX_EXPONENT = 30
_MIN_EXPONENT = -40


def _resolve_limit(raw: str | None, setting: str, default: Decimal) -> Decimal | None:
    """Parse one simulator notional limit. Unset means default; zero disables.

    Environment variables are strings, but this helper is also directly callable.
    Reject non-text inputs and bound Decimal representation/exponent before
    quantization so malformed configuration cannot leak AttributeError or
    Decimal InvalidOperation during application startup.
    """
    if raw is None:
        return default
    if not isinstance(raw, str):
        raise ValueError(f"{setting} must be supplied as text.")
    if len(raw) > _MAX_RAW_LENGTH:
        raise ValueError(f"{setting} exceeds the supported representation length.")
    cleaned = raw.strip()
    if not cleaned:
        return default
    try:
        value = Decimal(cleaned)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"{setting} must be a finite decimal.") from None
    if not value.is_finite():
        raise ValueError(f"{setting} must be a finite decimal.")
    parts = value.as_tuple()
    if len(parts.digits) > _MAX_DIGITS or not _MIN_EXPONENT <= parts.exponent <= _MAX_EXPONENT:
        raise ValueError(f"{setting} exceeds the supported precision or exponent.")
    if value and not _MIN_EXPONENT <= value.adjusted() <= _MAX_EXPONENT:
        raise ValueError(f"{setting} exceeds the supported magnitude.")
    if value < 0 or value > MAX_CONFIGURED_NOTIONAL:
        raise ValueError(f"{setting} must be between 0 and 1000000000000 INR.")
    if value == 0:
        return None
    try:
        with localcontext() as context:
            context.prec = 64
            rounded = value.quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ArithmeticError):
        raise ValueError(f"{setting} cannot be represented as an INR notional.") from None
    if rounded == 0:
        raise ValueError(f"{setting} must be at least 0.01 INR or 0 to disable.")
    return rounded


def resolve_max_order_notional(raw: str | None) -> Decimal | None:
    return _resolve_limit(raw, "FINAI_PAPER_MAX_ORDER_NOTIONAL", DEFAULT_MAX_ORDER_NOTIONAL)


def resolve_max_position_notional(raw: str | None) -> Decimal | None:
    return _resolve_limit(raw, "FINAI_PAPER_MAX_POSITION_NOTIONAL", DEFAULT_MAX_POSITION_NOTIONAL)


def format_limit(limit: Decimal | None) -> str | None:
    """Format a configured limit as a fixed two-decimal INR string."""
    if limit is None:
        return None
    with localcontext() as context:
        context.prec = 64
        return format(limit.quantize(CENT), "f")
