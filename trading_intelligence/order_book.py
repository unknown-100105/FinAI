"""Deterministic, conservative two-sided order-book depth walking.

Caller-supplied levels only; this is a research primitive, not an execution guarantee.
"""
from __future__ import annotations
from math import isfinite
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence


MAX_ORDER_BOOK_LEVELS = 5_000


def _levels(raw: Any, *, side: str) -> list[tuple[float, float]]:
    if not isinstance(raw, Sequence) or isinstance(raw, (str, bytes)) or not raw:
        raise ValueError(f"{side} levels must be a non-empty sequence")
    if len(raw) > MAX_ORDER_BOOK_LEVELS:
        raise ValueError(f"{side} levels must not exceed {MAX_ORDER_BOOK_LEVELS}")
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
    if not isinstance(side, str) or side not in {"buy", "sell"}:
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
    remaining, filled, notional, fills = requested, 0.0, 0.0, []
    for price, available in parsed:
        taken = min(remaining, available)
        if taken > 0:
            level_notional = taken * price
            next_notional = notional + level_notional
            # Finite inputs can still overflow during multiplication or
            # accumulation. Never return inf/NaN as apparently valid VWAP/P&L.
            if not isfinite(level_notional) or not isfinite(next_notional):
                raise ValueError("order-book notional exceeds finite numeric range")
            notional = next_notional
            next_filled = filled + taken
            if not isfinite(next_filled):
                raise ValueError("order-book filled quantity exceeds finite numeric range")
            filled = next_filled
            fills.append({"price": price, "quantity": taken})
            remaining -= taken
        # `taken` is bounded by `remaining`, so an exact full-level fill
        # already produces zero. Do not apply a relative epsilon here: doing
        # so can silently promote a tiny but real unfilled residual to a
        # complete fill and overstate executable depth.
        if remaining == 0.0:
            break
    complete = remaining == 0.0
    average = notional / filled if filled > 0 else None
    return {
        "side": side, "requested_quantity": requested,
        "filled_quantity": filled, "unfilled_quantity": remaining,
        "complete": complete, "notional": notional,
        # Do not round small but valid prices/notionals to zero. Rounding here
        # destroys the scale needed by downstream ratio checks and accounting.
        "average_price": average,
        "levels_consumed": len(fills), "fills": fills,
        "reason": None if complete else "ORDER_BOOK_DEPTH_INSUFFICIENT",
    }


def _cost_bps(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be finite and between 0 and 10000 bps")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field} must be finite and between 0 and 10000 bps") from exc
    if not isfinite(result) or result < 0 or result > 10_000:
        raise ValueError(f"{field} must be finite and between 0 and 10000 bps")
    return result



def _aware_datetime(value: Any, field: str) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"{field} must be an ISO-8601 timestamp") from exc
    else:
        raise ValueError(f"{field} must be an ISO-8601 timestamp")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _quote_freshness(
    buy_observed_at: Any,
    sell_observed_at: Any,
    now: Any,
    max_quote_age_seconds: Any,
    max_quote_skew_seconds: Any,
) -> dict[str, Any]:
    age_limit = _cost_seconds(max_quote_age_seconds, "max_quote_age_seconds")
    skew_limit = _cost_seconds(max_quote_skew_seconds, "max_quote_skew_seconds")
    if buy_observed_at is None or sell_observed_at is None:
        return {"valid": False, "reason": "QUOTE_TIMESTAMP_EVIDENCE_MISSING"}
    buy_time = _aware_datetime(buy_observed_at, "buy_observed_at")
    sell_time = _aware_datetime(sell_observed_at, "sell_observed_at")
    now_time = _aware_datetime(now, "now") if now is not None else datetime.now(timezone.utc)
    buy_age = (now_time - buy_time).total_seconds()
    sell_age = (now_time - sell_time).total_seconds()
    skew = abs((buy_time - sell_time).total_seconds())
    # Any future observation is rejected. A permissive clock-skew window can
    # make a not-yet-observed quote appear fresh enough to trade; callers must
    # normalize venue clocks before supplying timestamps.
    if buy_age < 0 or sell_age < 0:
        reason = "QUOTE_TIMESTAMP_IN_FUTURE"
    elif buy_age > age_limit or sell_age > age_limit:
        reason = "QUOTE_DATA_STALE"
    elif skew > skew_limit:
        reason = "QUOTE_TIMESTAMP_SKEW_EXCEEDED"
    else:
        reason = None
    return {
        "valid": reason is None,
        "reason": reason,
        "buy_age_seconds": round(max(0.0, buy_age), 6),
        "sell_age_seconds": round(max(0.0, sell_age), 6),
        "skew_seconds": round(skew, 6),
        "max_quote_age_seconds": age_limit,
        "max_quote_skew_seconds": skew_limit,
        "source": "CALLER_SUPPLIED_TIMESTAMPS",
    }


def _cost_seconds(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be finite and non-negative")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{field} must be finite and non-negative") from exc
    if not isfinite(result) or result < 0:
        raise ValueError(f"{field} must be finite and non-negative")
    return result

def evaluate_two_venue_depth(
    buy_asks: Any,
    sell_bids: Any,
    quantity: float,
    *,
    buy_fee_bps: float = 0,
    sell_fee_bps: float = 0,
    slippage_bps: float = 0,
    other_cost_bps: float = 0,
    funding_cost_bps: float = 0,
    borrow_cost_bps: float = 0,
    tax_cost_bps: float = 0,
    transfer_cost_bps: float = 0,
    minimum_net_edge_bps: float = 0,
    require_quote_timestamps: bool = False,
    buy_observed_at: Any = None,
    sell_observed_at: Any = None,
    now: Any = None,
    max_quote_age_seconds: float = 5,
    max_quote_skew_seconds: float = 1,
) -> dict[str, Any]:
    """Walk both legs and abstain unless estimated edge clears explicit costs.

    Fees are charged independently on each leg. Slippage is a caller-supplied
    round-trip allowance, subtracted once from gross edge. Neither is inferred
    from the supplied book.
    """
    buy_fee = _cost_bps(buy_fee_bps, "buy_fee_bps")
    sell_fee = _cost_bps(sell_fee_bps, "sell_fee_bps")
    slippage = _cost_bps(slippage_bps, "slippage_bps")
    other_cost = _cost_bps(other_cost_bps, "other_cost_bps")
    funding_cost = _cost_bps(funding_cost_bps, "funding_cost_bps")
    borrow_cost = _cost_bps(borrow_cost_bps, "borrow_cost_bps")
    tax_cost = _cost_bps(tax_cost_bps, "tax_cost_bps")
    transfer_cost = _cost_bps(transfer_cost_bps, "transfer_cost_bps")
    ancillary_cost = sum((other_cost, funding_cost, borrow_cost, tax_cost, transfer_cost))
    if not isfinite(ancillary_cost) or ancillary_cost > 10_000:
        raise ValueError("combined ancillary costs must be finite and at most 10000 bps")
    minimum = _cost_bps(minimum_net_edge_bps, "minimum_net_edge_bps")
    if not isinstance(require_quote_timestamps, bool):
        raise ValueError("require_quote_timestamps must be a boolean")
    freshness = None
    if require_quote_timestamps:
        freshness = _quote_freshness(
            buy_observed_at, sell_observed_at, now,
            max_quote_age_seconds, max_quote_skew_seconds,
        )
    elif buy_observed_at is not None or sell_observed_at is not None:
        freshness = _quote_freshness(
            buy_observed_at, sell_observed_at, now,
            max_quote_age_seconds, max_quote_skew_seconds,
        )
    buy = walk_book(buy_asks, quantity, side="buy")
    sell = walk_book(sell_bids, quantity, side="sell")
    complete = buy["complete"] and sell["complete"]
    edge = None
    if complete:
        # Validate the relative price ratio before subtracting or scaling.
        # Finite positive prices can still overflow to infinity or underflow
        # to zero during division; both outcomes make the reported bps edge
        # meaningless and must fail closed.
        price_ratio = sell["average_price"] / buy["average_price"]
        if not isfinite(price_ratio) or price_ratio <= 0:
            raise ValueError("order-book edge exceeds finite numeric range")
        edge = (price_ratio - 1.0) * 10_000
        if not isfinite(edge):
            raise ValueError("order-book edge exceeds finite numeric range")
    # Fees are charged against each leg's own notional, not as two
    # percentages of the buy notional. This matters for asymmetric prices.
    if edge is not None:
        buy_fee_fraction = buy_fee / 10_000
        sell_fee_fraction = sell_fee / 10_000
        net_proceeds = sell["average_price"] * (1 - sell_fee_fraction)
        gross_outlay = buy["average_price"] * (1 + buy_fee_fraction)
        net_edge = ((net_proceeds - gross_outlay) / buy["average_price"]) * 10_000 - slippage - ancillary_cost
        total_cost = edge - net_edge
        if not all(isfinite(value) for value in (net_proceeds, gross_outlay, net_edge, total_cost)):
            raise ValueError("order-book cost-adjusted edge exceeds finite numeric range")
    else:
        net_edge = None
        total_cost = buy_fee + sell_fee + slippage + ancillary_cost
        if not isfinite(total_cost):
            raise ValueError("order-book estimated costs exceed finite numeric range")
    freshness_valid = freshness is None or freshness["valid"]
    passes_edge = net_edge is not None and net_edge > minimum and freshness_valid
    reason = (
        freshness["reason"] if freshness is not None and not freshness_valid else
        None if passes_edge else
        "ORDER_BOOK_DEPTH_INSUFFICIENT" if not complete else
        "NET_EDGE_BELOW_MINIMUM"
    )
    # Quote-currency P&L is useful for sizing and review. Keep each fee
    # on its own leg's executed notional; slippage remains an explicit
    # round-trip estimate against buy notional, never an observed fill cost.
    # A complete book walk is not sufficient for a cash-flow estimate when
    # its timestamp evidence is stale, future-dated or unsynchronized. Keep
    # depth/edge diagnostics visible, but suppress all monetary P&L fields.
    pnl_available = complete and freshness_valid
    buy_notional = buy["notional"] if pnl_available else None
    sell_notional = sell["notional"] if pnl_available else None
    buy_fee_amount = buy_notional * buy_fee / 10_000 if pnl_available else None
    sell_fee_amount = sell_notional * sell_fee / 10_000 if pnl_available else None
    slippage_amount = buy_notional * slippage / 10_000 if pnl_available else None
    other_cost_amount = buy_notional * other_cost / 10_000 if pnl_available else None
    funding_cost_amount = buy_notional * funding_cost / 10_000 if pnl_available else None
    borrow_cost_amount = buy_notional * borrow_cost / 10_000 if pnl_available else None
    tax_cost_amount = buy_notional * tax_cost / 10_000 if pnl_available else None
    transfer_cost_amount = buy_notional * transfer_cost / 10_000 if pnl_available else None
    gross_pnl = sell_notional - buy_notional if pnl_available else None
    net_pnl = (
        gross_pnl - buy_fee_amount - sell_fee_amount - slippage_amount - other_cost_amount
        - funding_cost_amount - borrow_cost_amount - tax_cost_amount - transfer_cost_amount
        if pnl_available else None
    )
    if pnl_available and not all(isfinite(value) for value in (
        buy_notional, sell_notional, buy_fee_amount, sell_fee_amount,
        slippage_amount, other_cost_amount, funding_cost_amount, borrow_cost_amount,
        tax_cost_amount, transfer_cost_amount, gross_pnl, net_pnl,
    )):
        raise ValueError("order-book estimated P&L exceeds finite numeric range")
    # Preserve raw quote-currency precision in accounting fields. Rounding to a
    # fixed 12 decimal places can turn valid small-notional instruments (for
    # example, sub-pico quote units) into zero and break P&L/edge reconciliation.
    # Presentation layers may format values for display; the API keeps the
    # underlying finite float for downstream sizing and audit calculations.
    return {
        "complete": complete, "requested_quantity": float(quantity),
        "buy": buy, "sell": sell,
        "matched_quantity": min(buy["filled_quantity"], sell["filled_quantity"]),
        "buy_notional": buy_notional if pnl_available else None,
        "sell_notional": sell_notional if pnl_available else None,
        "gross_pnl_quote": gross_pnl if pnl_available else None,
        "estimated_buy_fee_quote": buy_fee_amount if pnl_available else None,
        "estimated_sell_fee_quote": sell_fee_amount if pnl_available else None,
        "estimated_slippage_quote": slippage_amount if pnl_available else None,
        "estimated_other_cost_quote": other_cost_amount if pnl_available else None,
        "estimated_funding_cost_quote": funding_cost_amount if pnl_available else None,
        "estimated_borrow_cost_quote": borrow_cost_amount if pnl_available else None,
        "estimated_tax_cost_quote": tax_cost_amount if pnl_available else None,
        "estimated_transfer_cost_quote": transfer_cost_amount if pnl_available else None,
        "estimated_net_pnl_quote": net_pnl if pnl_available else None,
        "pnl_quote_currency": "UNSPECIFIED_CALLER_INSTRUMENT_QUOTE",
        # Preserve the decision precision in the API response. Rounding to 8
        # decimal bps can report zero while the unrounded edge passed a strict
        # positive minimum-net-edge gate.
        "gross_edge_bps": edge if edge is not None else None,
        "estimated_cost_bps": total_cost,
        "net_edge_bps": net_edge if net_edge is not None else None,
        "minimum_net_edge_bps": minimum,
        "decision": "DEPTH_COMPLETE" if passes_edge else "NO_TRADE",
        "reason": reason,
        "quote_freshness": freshness or {"valid": None, "source": "NOT_REQUIRED"},
        "cost_assumptions": {
            "buy_fee_bps": buy_fee, "sell_fee_bps": sell_fee,
            "round_trip_slippage_bps": slippage,
            "other_cost_bps_on_buy_notional": other_cost,
            "funding_cost_bps_on_buy_notional": funding_cost,
            "borrow_cost_bps_on_buy_notional": borrow_cost,
            "tax_cost_bps_on_buy_notional": tax_cost,
            "transfer_cost_bps_on_buy_notional": transfer_cost,
            "combined_ancillary_cost_bps": ancillary_cost,
            "source": "CALLER_SUPPLIED_ESTIMATES",
        },
        "limitations": [
            "Caller-supplied levels are not authenticated market data.",
            "Fees and slippage are caller-supplied estimates, not venue schedules or observed fills.",
            "Optional timestamp checks validate caller-supplied age/skew only; they do not authenticate the feed or venue clock.",
            "Funding, borrow, tax, transfer and other cost reserves are caller estimates on buy notional; none is independently derived or verified.",
            "Queue priority, cancellations, latency and residual hedge risk are not modeled.",
            "A complete depth walk is a research estimate, not a fill guarantee.",
        ],
    }
