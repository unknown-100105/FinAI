"""Fail-closed aggregation of persisted long-position stop risk.

This pure helper deliberately treats an unprotected open position as unknown risk,
not zero risk. It is suitable for paper-ledger integration and deterministic tests;
it does not model gaps, slippage, FX conversion, short positions or broker margin.
"""
from __future__ import annotations

import unicodedata
from decimal import Decimal, DecimalException, InvalidOperation, ROUND_CEILING, localcontext
from typing import Any, Iterable, Mapping

CENT = Decimal("0.01")
_UNSAFE_UNICODE_CATEGORIES = {"Cc", "Cf", "Cs", "Zl", "Zp"}


class StopRiskError(ValueError):
    """Invalid persisted position data; callers must fail closed."""


def _normalize_symbol(value: Any) -> str:
    """Normalize ticker identity without coercing arbitrary values to text."""
    if not isinstance(value, str):
        raise StopRiskError("position symbol must be text")
    normalized = unicodedata.normalize("NFC", value).strip().upper()
    if any(unicodedata.category(char) in _UNSAFE_UNICODE_CATEGORIES for char in normalized):
        raise StopRiskError("position symbol contains an unsafe control or formatting character")
    if (
        not normalized
        or len(normalized) > 24
        or not normalized[0].isalnum()
        or any(not (char.isalnum() or char in "._-") for char in normalized)
    ):
        raise StopRiskError("position symbol must be 1–24 letters, digits, dots, hyphens or underscores")
    return normalized


def _decimal(value: Any, field: str) -> Decimal:
    # Persisted JSON/SQLite values must not trigger unbounded decimal parsing.
    # bool is an int subclass, but is never a meaningful financial quantity.
    if isinstance(value, bool) or value is None:
        raise StopRiskError(f"{field} must be a valid decimal")
    raw = str(value)
    if len(raw) > 64:
        raise StopRiskError(f"{field} exceeds the supported decimal representation")
    try:
        result = Decimal(raw)
    except (InvalidOperation, TypeError, ValueError):
        raise StopRiskError(f"{field} must be a valid decimal") from None
    if not result.is_finite():
        raise StopRiskError(f"{field} must be finite")
    if result and result.copy_abs().adjusted() > 30:
        raise StopRiskError(f"{field} exceeds the supported magnitude")
    if len(result.as_tuple().digits) > 40:
        raise StopRiskError(f"{field} exceeds the supported precision")
    return result


def summarize_open_stop_risk(positions: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Return known stop risk and completeness for long paper positions.

    Each row requires symbol, quantity and average_cost. A positive open quantity
    also requires stop_price and multiplier. If any open position has no stop,
    total_stop_risk is None and complete is False; callers must not substitute 0.
    Positive per-position risk is rounded upward to the next INR paisa so display
    precision cannot understate risk. The portfolio total is the sum of those
    conservative, displayed position amounts.
    """
    total = Decimal("0")
    protected: list[dict[str, str]] = []
    unprotected: list[str] = []
    seen: set[str] = set()

    for row in positions:
        if not isinstance(row, Mapping):
            raise StopRiskError("each position must be an object")
        symbol = _normalize_symbol(row.get("symbol", ""))
        if symbol in seen:
            raise StopRiskError(f"duplicate position symbol: {symbol}")
        seen.add(symbol)

        quantity = _decimal(row.get("quantity"), f"{symbol}.quantity")
        if quantity < 0:
            raise StopRiskError(f"{symbol}.quantity cannot be negative")
        if quantity == 0:
            continue
        average_cost = _decimal(row.get("average_cost"), f"{symbol}.average_cost")
        if average_cost <= 0:
            raise StopRiskError(f"{symbol}.average_cost must be positive")

        raw_stop = row.get("stop_price")
        raw_multiplier = row.get("multiplier")
        if raw_stop is None or raw_multiplier is None:
            unprotected.append(symbol)
            continue

        stop = _decimal(raw_stop, f"{symbol}.stop_price")
        multiplier = _decimal(raw_multiplier, f"{symbol}.multiplier")
        if stop <= 0 or stop >= average_cost:
            raise StopRiskError(f"{symbol}.stop_price must be positive and below average_cost for a long position")
        if multiplier <= 0 or multiplier > Decimal("1000000"):
            raise StopRiskError(f"{symbol}.multiplier must be in (0, 1000000]")

        try:
            # Extra precision makes bounded results independent of the ambient
            # process Decimal context.
            with localcontext() as context:
                context.prec = 80
                raw_risk = (average_cost - stop) * quantity * multiplier
                # A sub-paisa positive exposure is never displayed as zero.
                risk = raw_risk.quantize(CENT, rounding=ROUND_CEILING)
                total += risk
        except DecimalException:
            raise StopRiskError(f"{symbol}.stop risk is outside the supported numeric range") from None
        protected.append({"symbol": symbol, "risk_amount": str(risk)})

    complete = not unprotected
    # Serialize under the same explicit precision policy as accumulation.
    # A valid bounded total can exceed the process-wide Decimal precision.
    with localcontext() as context:
        context.prec = 80
        total_text = str(total.quantize(CENT)) if complete else None
    return {
        "complete": complete,
        "total_stop_risk": total_text,
        "protected_positions": protected,
        "unprotected_symbols": sorted(unprotected),
        "open_position_count": len(protected) + len(unprotected),
        "currency": "INR",
        "method": "SUM(CEILING_TO_PAISE((AVERAGE_COST - STOP_PRICE) * QUANTITY * MULTIPLIER))",
        "assumptions": [
            "Long positions only; stop must be below average cost.",
            "A missing stop or multiplier makes aggregate risk unknown, never zero.",
            "Positive per-position risk rounds upward to the next paisa; displayed totals are conservative.",
            "Stop risk excludes gaps, slippage, fees, taxes, FX conversion and liquidity effects.",
            "Persisted prices and multipliers must be validated against trusted instrument metadata before production use.",
        ],
    }
