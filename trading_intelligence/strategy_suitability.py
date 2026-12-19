"""Deterministic, fail-closed strategy suitability ranking.

This is a research/scanner decision aid, not a price predictor or order router.
All market facts must be supplied with provenance by an upstream data adapter.
"""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
from typing import Any, Mapping, Sequence

from trading_intelligence.order_book import evaluate_two_venue_depth

# These are strategy identifiers, not AI model families.  The options
# payoff/Greeks engine remains the source of leg-level valuation; suitability
# only checks that a candidate is in the correct market and has verified
# contract metadata before it can be considered.
OPTIONS_STRATEGY_STYLES = {
    "long_call", "long_put", "short_call", "short_put", "cash_secured_put",
    "covered_call", "protective_put", "collar", "long_straddle",
    "short_straddle", "long_strangle", "short_strangle", "iron_condor",
    "butterfly", "calendar_spread", "diagonal_spread", "vertical_spread",
}
SUPPORTED_STYLES = {
    "trend_following", "momentum", "mean_reversion", "breakout",
    "pairs", "statistical_arbitrage", "market_neutral", "hedging", "scalping_research",
    "futures_directional", "options_multi_leg", *OPTIONS_STRATEGY_STYLES,
    "long_term_investing", "swing_trading", "intraday_trading",
    "event_driven", "ipo_event_driven", "cross_venue_arbitrage",
    "calendar_arbitrage", "basis_arbitrage", "funding_arbitrage",
}
SUPPORTED_ASSET_CLASSES = {"equity", "etf", "index", "commodity", "fx", "crypto", "futures", "options"}
SUPPORTED_REGIMES = {"trending", "ranging", "volatile", "unknown"}
STYLE_REGIME_FIT = {
    "trend_following": {"trending": 1.0, "ranging": 0.2, "volatile": 0.35},
    "momentum": {"trending": 1.0, "ranging": 0.3, "volatile": 0.45},
    "mean_reversion": {"trending": 0.25, "ranging": 1.0, "volatile": 0.2},
    "breakout": {"trending": 0.8, "ranging": 0.65, "volatile": 0.35},
    "pairs": {"trending": 0.55, "ranging": 0.85, "volatile": 0.25},
    "statistical_arbitrage": {"trending": 0.5, "ranging": 0.85, "volatile": 0.2},
    "market_neutral": {"trending": 0.65, "ranging": 0.8, "volatile": 0.4},
    "hedging": {"trending": 0.6, "ranging": 0.6, "volatile": 1.0},
    "scalping_research": {"trending": 0.4, "ranging": 0.4, "volatile": 0.15},
    "futures_directional": {"trending": 0.9, "ranging": 0.35, "volatile": 0.25},
    "options_multi_leg": {"trending": 0.55, "ranging": 0.75, "volatile": 0.45},
    "long_term_investing": {"trending": 0.85, "ranging": 0.65, "volatile": 0.35},
    "swing_trading": {"trending": 0.9, "ranging": 0.55, "volatile": 0.3},
    "intraday_trading": {"trending": 0.75, "ranging": 0.65, "volatile": 0.25},
    "event_driven": {"trending": 0.55, "ranging": 0.55, "volatile": 0.55},
    "ipo_event_driven": {"trending": 0.55, "ranging": 0.55, "volatile": 0.45},
    "cross_venue_arbitrage": {"trending": 0.5, "ranging": 0.8, "volatile": 0.3},
    "calendar_arbitrage": {"trending": 0.5, "ranging": 0.75, "volatile": 0.35},
    "basis_arbitrage": {"trending": 0.55, "ranging": 0.75, "volatile": 0.3},
    "funding_arbitrage": {"trending": 0.45, "ranging": 0.7, "volatile": 0.25},
    "long_call": {"trending": 0.75, "ranging": 0.35, "volatile": 0.55},
    "long_put": {"trending": 0.55, "ranging": 0.35, "volatile": 0.8},
    "short_call": {"trending": 0.25, "ranging": 0.7, "volatile": 0.15},
    "short_put": {"trending": 0.35, "ranging": 0.7, "volatile": 0.2},
    "cash_secured_put": {"trending": 0.45, "ranging": 0.8, "volatile": 0.25},
    "covered_call": {"trending": 0.55, "ranging": 0.85, "volatile": 0.55},
    "protective_put": {"trending": 0.65, "ranging": 0.6, "volatile": 0.9},
    "collar": {"trending": 0.6, "ranging": 0.8, "volatile": 0.8},
    "long_straddle": {"trending": 0.45, "ranging": 0.25, "volatile": 0.95},
    "short_straddle": {"trending": 0.5, "ranging": 0.85, "volatile": 0.15},
    "long_strangle": {"trending": 0.45, "ranging": 0.25, "volatile": 0.9},
    "short_strangle": {"trending": 0.5, "ranging": 0.8, "volatile": 0.15},
    "iron_condor": {"trending": 0.25, "ranging": 0.9, "volatile": 0.15},
    "butterfly": {"trending": 0.4, "ranging": 0.8, "volatile": 0.3},
    "calendar_spread": {"trending": 0.55, "ranging": 0.8, "volatile": 0.45},
    "diagonal_spread": {"trending": 0.65, "ranging": 0.65, "volatile": 0.4},
    "vertical_spread": {"trending": 0.7, "ranging": 0.6, "volatile": 0.5},
}


def _finite(value: Any, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be numeric")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        # Python integers are unbounded; float(10**N) can raise OverflowError
        # before isfinite() is reached. Keep malformed candidates on the
        # documented validation path instead of leaking an implementation error.
        raise ValueError(f"{field} must be numeric") from None
    if not isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


