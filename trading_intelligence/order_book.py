"""Deterministic, conservative two-sided order-book depth walking.

Caller-supplied levels only; this is a research primitive, not an execution guarantee.
"""
from __future__ import annotations
from math import isfinite
from typing import Any, Mapping, Sequence


def _levels(raw: Any, *, side: str) -> list[tuple[float, float]]:
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)) or not raw:
        raise ValueError(f"{side} levels must be a non-empty sequence")
    parsed = []
    for level in raw:
        if isinstance(level, Mapping):
            price, size = level.get("price"), level.get("size")
        elif isinstance(level, Sequence) and not isinstance(level, (str, bytes)) and len(level) == 2:
            price, size = level
        else:
            raise ValueError(f"each {side} level must contain price and size")
        if isinstance(price, bool) or isinstance(size, bool):
            raise ValueError(f"{side} price and size must be numeric")
        try:
            p, q = float(price), float(size)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{side} price and size must be numeric") from exc
        if not isfinite(p) or not isfinite(q) or p <= 0 or q <= 0:
            raise ValueError(f"{side} price and size must be finite and positive")
        parsed.append((p, q))
    expected = sorted(parsed, key=lambda item: item[0], reverse=(side == "bids"))
    if parsed != expected:
        raise ValueError(f"{side} levels must be sorted by best price first")
    if len({price for price, _ in parsed}) != len(parsed):
        raise ValueError(f"{side} levels must not contain duplicate prices")
    return parsed


def walk_book(levels: Any, quantity: float, *, side: str) -> dict[str, Any]:
    """Walk asks to buy or bids to sell; never extrapolate partial depth."""
    if side not in {"buy", "sell"}:
        raise ValueError("side must be 'buy' or 'sell'")
    if isinstance(quantity, bool):
        raise ValueError("quantity must be finite and positive")
    try:
        requested = float(quantity)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("quantity must be finite and positive") from exc
    if not isfinite(requested) or requested <= 0:
        raise ValueError("quantity must be finite and positive")
    parsed = _levels(levels, side="asks" if side == "buy" else "bids")
    remaining, notional, fills = requested, 0.0, []
    for price, available in parsed:
        taken = min(remaining, available)
        if taken > 0:
            notional += taken * price
            fills.append({"price": price, "quantity": taken})
            remaining -= taken
        if remaining <= max(1e-12, requested * 1e-12):
            remaining = 0.0
            break
    filled = requested - remaining
    complete = remaining == 0.0
    average = notional / filled if filled > 0 else None
    return {
        "side": side, "requested_quantity": requested,
        "filled_quantity": filled, "unfilled_quantity": remaining,
        "complete": complete, "notional": round(notional, 12),
        "average_price": round(average, 12) if average is not None else None,
        "levels_consumed": len(fills), "fills": fills,
        "reason": None if complete else "ORDER_BOOK_DEPTH_INSUFFICIENT",
    }


def evaluate_two_venue_depth(buy_asks: Any, sell_bids: Any, quantity: float) -> dict[str, Any]:
    """Evaluate buy-at-asks / sell-at-bids using full depth and matched quantity."""
    buy = walk_book(buy_asks, quantity, side="buy")
    sell = walk_book(sell_bids, quantity, side="sell")
    complete = buy["complete"] and sell["complete"]
    edge = (sell["average_price"] / buy["average_price"] - 1) * 10_000 if complete else None
    return {
        "complete": complete, "requested_quantity": float(quantity),
        "buy": buy, "sell": sell,
        "matched_quantity": min(buy["filled_quantity"], sell["filled_quantity"]),
        "gross_edge_bps": round(edge, 8) if edge is not None else None,
        "decision": "DEPTH_COMPLETE" if complete else "NO_TRADE",
        "reason": None if complete else "ORDER_BOOK_DEPTH_INSUFFICIENT",
        "limitations": [
            "Caller-supplied levels are not authenticated market data.",
            "Queue priority, cancellations, latency, fees, funding, borrow and residual hedge risk are not modeled.",
            "A complete depth walk is a research estimate, not a fill guarantee.",
        ],
    }
