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
        # Python integers are unbounded; float(10**N) can overflow before
        # isfinite() is reached. Normalize it to the public validation error.
        raise ValueError(f"{field} must be numeric") from None
    if not isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


def _funding_edge_by_direction(
    candidate: Mapping[str, Any], parsed_quotes: Sequence[tuple],
    context: Mapping[str, Any],
) -> dict[str, float] | str:
    """Validate matched funding observations and calculate signed carry.

    Positive rates mean longs pay shorts. For BUY A / SELL B, the carry
    benefit is therefore rate_B - rate_A, per common funding interval.
    """
    evidence = candidate.get("funding_evidence")
    if not isinstance(evidence, Sequence) or isinstance(evidence, (str, bytes)) or len(evidence) != 2:
        return "FUNDING_RATE_EVIDENCE_MISSING"
    try:
        horizon = _finite(candidate.get("funding_horizon_intervals"), "funding_horizon_intervals")
        if not 1 <= horizon <= 1000 or horizon != int(horizon):
            return "FUNDING_RATE_EVIDENCE_INVALID"
        max_age = _finite(context.get("max_data_age_seconds"), "max_data_age_seconds")
        rates = []
        intervals = []
        stamps = []
        now = datetime.now(timezone.utc)
        for index, item in enumerate(evidence):
            if not isinstance(item, Mapping):
                return "FUNDING_RATE_EVIDENCE_INVALID"
            if (str(item.get("venue", "")).strip() != parsed_quotes[index][0]
                    or str(item.get("contract_id", "")).strip() != parsed_quotes[index][1]):
                return "FUNDING_RATE_QUOTE_IDENTITY_MISMATCH"
            rate = _finite(item.get("rate_bps_per_interval"), "rate_bps_per_interval")
            interval = _finite(item.get("interval_hours"), "interval_hours")
            stamp = item.get("observed_at")
            if not -10000 <= rate <= 10000 or interval <= 0 or interval > 168 or not isinstance(stamp, str):
                return "FUNDING_RATE_EVIDENCE_INVALID"
            observed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if observed.tzinfo is None or observed.utcoffset() is None:
                return "FUNDING_RATE_EVIDENCE_INVALID"
            age = (now - observed.astimezone(timezone.utc)).total_seconds()
            if age < -30 or age < 0 or age > max_age:
                return "FUNDING_RATE_EVIDENCE_STALE_OR_UNVERIFIED"
            rates.append(rate)
            intervals.append(interval)
            stamps.append(observed.astimezone(timezone.utc))
        if abs(intervals[0] - intervals[1]) > 1e-9:
            return "FUNDING_INTERVALS_NOT_COMPARABLE"
        if abs((stamps[0] - stamps[1]).total_seconds()) > _finite(context.get("max_quote_skew_seconds", 2), "max_quote_skew_seconds"):
            return "FUNDING_OBSERVATIONS_NOT_SYNCHRONIZED"
        a_to_b = (rates[1] - rates[0]) * int(horizon)
        return {
            "BUY_VENUE_A_SELL_VENUE_B": a_to_b,
            "BUY_VENUE_B_SELL_VENUE_A": -a_to_b,
        }
    except (ValueError, TypeError, OverflowError):
        return "FUNDING_RATE_EVIDENCE_INVALID"


def _arbitrage_quote_evidence(candidate: Mapping[str, Any], context: Mapping[str, Any], style: str) -> str | None:
    """Require two independently timestamped executable quote snapshots."""
    evidence = candidate.get("quote_evidence")
    if not isinstance(evidence, Sequence) or isinstance(evidence, (str, bytes)) or len(evidence) != 2:
        return "ARBITRAGE_QUOTE_EVIDENCE_MISSING"
    try:
        max_age = _finite(context.get("max_data_age_seconds"), "max_data_age_seconds")
        max_skew = _finite(context.get("max_quote_skew_seconds", 2.0), "max_quote_skew_seconds")
        if max_age <= 0 or max_skew < 0:
            return "ARBITRAGE_QUOTE_POLICY_INVALID"
        parsed = []
        for quote in evidence:
            if not isinstance(quote, Mapping):
                return "ARBITRAGE_QUOTE_EVIDENCE_INVALID"
            venue = str(quote.get("venue", "")).strip()
            contract = str(quote.get("contract_id", "")).strip()
            underlying = str(quote.get("underlying_id", "")).strip()
            bid = _finite(quote.get("bid"), "quote bid")
            ask = _finite(quote.get("ask"), "quote ask")
            stamp = quote.get("observed_at")
            if not venue or not contract or not underlying or bid <= 0 or ask < bid or not isinstance(stamp, str):
                return "ARBITRAGE_QUOTE_EVIDENCE_INVALID"
            observed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if observed.tzinfo is None or observed.utcoffset() is None:
                return "ARBITRAGE_QUOTE_EVIDENCE_INVALID"
            parsed.append((venue, contract, underlying, observed.astimezone(timezone.utc)))
        now = datetime.now(timezone.utc)
        ages = [(now - item[3]).total_seconds() for item in parsed]
        # A future-dated observation has not yet been observed at evaluation
        # time. Do not grant a clock-skew grace window to a tradeability gate.
        if any(age < 0 for age in ages):
            return "ARBITRAGE_QUOTE_FUTURE_TIMESTAMP"
        if any(age > max_age for age in ages):
            return "ARBITRAGE_QUOTES_STALE"
        if abs((parsed[0][3] - parsed[1][3]).total_seconds()) > max_skew:
            return "ARBITRAGE_QUOTES_NOT_SYNCHRONIZED"
        # Validate leg identity before any style-specific carry requirement so
        # malformed two-leg structures report the primary structural defect.
        if parsed[0][2] != parsed[1][2]:
            return "ARBITRAGE_QUOTES_REQUIRE_SAME_UNDERLYING"
        if style in {"cross_venue_arbitrage", "funding_arbitrage"} and parsed[0][0] == parsed[1][0]:
            return "CROSS_VENUE_QUOTES_REQUIRE_DISTINCT_VENUES"
        if style in {"calendar_arbitrage", "basis_arbitrage"} and parsed[0][1] == parsed[1][1]:
            return "ARBITRAGE_QUOTES_REQUIRE_DISTINCT_CONTRACTS"
        try:
            desired_quantity = _finite(candidate.get("desired_quantity"), "desired_quantity")
            slippage_bps = _finite(candidate.get("estimated_slippage_bps"), "estimated_slippage_bps")
            if desired_quantity <= 0 or slippage_bps < 0:
                return "ARBITRAGE_EXECUTION_COSTS_INVALID"
            fee_bps = [_finite(item.get("fee_bps"), "quote fee_bps") for item in evidence]
            if any(fee < 0 for fee in fee_bps):
                return "ARBITRAGE_EXECUTION_COSTS_INVALID"
            cost_bps = fee_bps[0] + fee_bps[1] + slippage_bps
            top_of_book_cross = (
                _finite(evidence[1].get("bid"), "quote bid") > _finite(evidence[0].get("ask"), "quote ask")
                or _finite(evidence[0].get("bid"), "quote bid") > _finite(evidence[1].get("ask"), "quote ask")
            )
            if not top_of_book_cross:
                return "ARBITRAGE_NO_EXECUTABLE_CROSS_SPREAD"
            has_depth = ["asks" in item or "bids" in item for item in evidence]
            if any(has_depth) and not all("asks" in item and "bids" in item for item in evidence):
                return "ARBITRAGE_ORDER_BOOK_DEPTH_INCOMPLETE"
            if all(has_depth):
                for quote in evidence:
                    for side, field in (("asks", "ask"), ("bids", "bid")):
                        levels = quote[side]
                        if not isinstance(levels, Sequence) or isinstance(levels, (str, bytes)) or not levels:
                            return "ARBITRAGE_ORDER_BOOK_DEPTH_INVALID"
                        first = levels[0]
                        if isinstance(first, Mapping):
                            best_price = _finite(first.get("price"), f"{side} best price")
                        elif isinstance(first, Sequence) and not isinstance(first, (str, bytes)) and len(first) == 2:
                            best_price = _finite(first[0], f"{side} best price")
                        else:
                            return "ARBITRAGE_ORDER_BOOK_DEPTH_INVALID"
                        quote_price = _finite(quote.get(field), f"quote {field}")
                        if abs(best_price - quote_price) > max(1e-9, abs(quote_price) * 1e-9):
                            return "ARBITRAGE_TOP_OF_BOOK_DEPTH_MISMATCH"
                directions = [
                    ("BUY_VENUE_A_SELL_VENUE_B", evaluate_two_venue_depth(evidence[0]["asks"], evidence[1]["bids"], desired_quantity)),
                    ("BUY_VENUE_B_SELL_VENUE_A", evaluate_two_venue_depth(evidence[1]["asks"], evidence[0]["bids"], desired_quantity)),
                ]
                positive_l1 = {
                    "BUY_VENUE_A_SELL_VENUE_B": _finite(evidence[1].get("bid"), "quote bid") > _finite(evidence[0].get("ask"), "quote ask"),
                    "BUY_VENUE_B_SELL_VENUE_A": _finite(evidence[0].get("bid"), "quote bid") > _finite(evidence[1].get("ask"), "quote ask"),
                }
                positive_complete_routes = [(direction, result) for direction, result in directions if positive_l1[direction] and result["complete"]]
                if not positive_complete_routes:
                    return "ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT"
                if not any(result["gross_edge_bps"] is not None and result["gross_edge_bps"] > 0 for _, result in positive_complete_routes):
                    return "ARBITRAGE_DEPTH_IMPACT_ERASES_GROSS_EDGE"
                viable = [
                    (result["gross_edge_bps"] - cost_bps, result["gross_edge_bps"], direction, result)
                    for direction, result in directions
                    if result["complete"] and result["gross_edge_bps"] is not None
                ]
                candidate["_validated_arbitrage_depth_mode"] = "MULTI_LEVEL_VWAP"
            else:
                ask_sizes = [_finite(item.get("ask_size"), "quote ask_size") for item in evidence]
                bid_sizes = [_finite(item.get("bid_size"), "quote bid_size") for item in evidence]
                if any(size < 0 for size in ask_sizes + bid_sizes):
                    return "ARBITRAGE_EXECUTION_COSTS_INVALID"
                ask_0, ask_1 = _finite(evidence[0].get("ask"), "quote ask"), _finite(evidence[1].get("ask"), "quote ask")
                bid_0, bid_1 = _finite(evidence[0].get("bid"), "quote bid"), _finite(evidence[1].get("bid"), "quote bid")
                directions = [
                    ("BUY_VENUE_A_SELL_VENUE_B", (bid_1 - ask_0) / ask_0 * 10000, ask_sizes[0], bid_sizes[1]),
                    ("BUY_VENUE_B_SELL_VENUE_A", (bid_0 - ask_1) / ask_1 * 10000, ask_sizes[1], bid_sizes[0]),
                ]
                positive_cross = any(gross > 0 for _, gross, _, _ in directions)
                viable = [(gross - cost_bps, gross, direction, None) for direction, gross, buy_size, sell_size in directions if gross > 0 and buy_size >= desired_quantity and sell_size >= desired_quantity]
                candidate["_validated_arbitrage_depth_mode"] = "TOP_OF_BOOK_ONLY"
                if not positive_cross:
                    return "ARBITRAGE_NO_EXECUTABLE_CROSS_SPREAD"
        except (ValueError, TypeError, OverflowError, KeyError):
            return "ARBITRAGE_EXECUTION_COSTS_MISSING"
        if not viable:
            return "ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT"
        funding_by_direction = {"BUY_VENUE_A_SELL_VENUE_B": 0.0, "BUY_VENUE_B_SELL_VENUE_A": 0.0}
        if style == "funding_arbitrage":
            funding = _funding_edge_by_direction(candidate, parsed, context)
            if isinstance(funding, str):
                return funding
            funding_by_direction = funding
        viable = [
            (net + funding_by_direction[direction], gross, direction, result, funding_by_direction[direction])
            for net, gross, direction, result in viable
        ]
        best = max(viable, key=lambda item: item[0])
        # Finite inputs can still overflow during subtraction, division or
        # funding-horizon multiplication. Never serialize Infinity/NaN as a
        # seemingly reviewable arbitrage edge.
        derived = [best[0], best[1], cost_bps, best[4]]
        if best[3] is not None:
            derived.extend([
                best[3]["buy"]["average_price"],
                best[3]["sell"]["average_price"],
            ])
        if not all(isinstance(value, (int, float)) and isfinite(value) for value in derived):
            return "ARBITRAGE_ARITHMETIC_OVERFLOW"
        if best[0] <= 0:
            return "ARBITRAGE_NET_EDGE_ERASED_BY_COSTS"
        candidate["_validated_arbitrage_net_edge_bps"] = best[0]
        candidate["_validated_arbitrage_gross_edge_bps"] = best[1]
        candidate["_validated_arbitrage_cost_bps"] = cost_bps
        candidate["_validated_arbitrage_direction"] = best[2]
        candidate["_validated_arbitrage_funding_edge_bps"] = best[4]
        if best[3] is not None:
            candidate["_validated_arbitrage_buy_vwap"] = best[3]["buy"]["average_price"]
            candidate["_validated_arbitrage_sell_vwap"] = best[3]["sell"]["average_price"]
        if parsed[0][2] != parsed[1][2]:
            return "ARBITRAGE_QUOTES_REQUIRE_SAME_UNDERLYING"
        if style in {"cross_venue_arbitrage", "funding_arbitrage"} and parsed[0][0] == parsed[1][0]:
            return "CROSS_VENUE_QUOTES_REQUIRE_DISTINCT_VENUES"
        if style in {"calendar_arbitrage", "basis_arbitrage"} and parsed[0][1] == parsed[1][1]:
            return "ARBITRAGE_QUOTES_REQUIRE_DISTINCT_CONTRACTS"
    except (ValueError, TypeError, OverflowError):
        return "ARBITRAGE_QUOTE_EVIDENCE_INVALID"
    return None


def rank_strategy_candidates(context: Mapping[str, Any], candidates: Sequence[Mapping[str, Any]], *, minimum_net_edge_bps: float = 0.0, minimum_score: float = 0.55) -> dict[str, Any]:
    """Rank declared strategies; scores are heuristic suitability, not probabilities."""
    min_edge = _finite(minimum_net_edge_bps, "minimum_net_edge_bps")
    min_score = _finite(minimum_score, "minimum_score")
    if min_edge < 0 or not 0 <= min_score <= 1:
        raise ValueError("minimum edge must be non-negative and minimum score in [0, 1]")
    if not isinstance(candidates, Sequence) or isinstance(candidates, (str, bytes)):
        raise ValueError("candidates must be a sequence")
    if len(candidates) > 100:
        raise ValueError("at most 100 candidates are supported")
    require_mtf = context.get("require_multi_timeframe_confirmation", False)
    if not isinstance(require_mtf, bool):
        raise ValueError("require_multi_timeframe_confirmation must be boolean")
    asset = str(context.get("asset_class", "")).strip().lower()
    regime = str(context.get("regime", "unknown")).strip().lower()
    status = str(context.get("data_status", "")).strip().upper()
    reasons: list[str] = []
    if asset not in SUPPORTED_ASSET_CLASSES:
        reasons.append("ASSET_CLASS_UNSUPPORTED_OR_UNKNOWN")
    if regime not in SUPPORTED_REGIMES or regime == "unknown":
        reasons.append("MARKET_REGIME_UNKNOWN")
    if status != "VALID":
        reasons.append("MARKET_DATA_NOT_VALID")
    if asset in {"futures", "options"} and context.get("contract_metadata_valid") is not True:
        reasons.append("DERIVATIVE_CONTRACT_METADATA_UNVERIFIED")
    try:
        max_age = _finite(context.get("max_data_age_seconds"), "max_data_age_seconds")
        if max_age <= 0:
            raise ValueError("max_data_age_seconds must be positive")
        observed_at = context.get("observed_at")
        if observed_at is not None:
            if not isinstance(observed_at, str):
                raise ValueError("observed_at must be an ISO-8601 string")
            parsed = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                raise ValueError("observed_at must include a timezone")
            age = (datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)).total_seconds()
            if age < -30:
                reasons.append("MARKET_DATA_FRESHNESS_UNVERIFIED")
            elif age < 0 or age > max_age:
                reasons.append("MARKET_DATA_STALE_OR_INVALID")
        else:
            age = _finite(context.get("observed_age_seconds"), "observed_age_seconds")
            if age < 0 or age > max_age:
                reasons.append("MARKET_DATA_STALE_OR_INVALID")
    except (ValueError, TypeError, OverflowError):
        reasons.append("MARKET_DATA_FRESHNESS_MISSING_OR_INVALID")

    ranked = []
    for index, original in enumerate(candidates):
        if not isinstance(original, Mapping):
            raise ValueError("each candidate must be an object")
        candidate = dict(original)
        style = str(candidate.get("style", "")).strip().lower()
        edge = _finite(candidate.get("expected_edge_bps"), "expected_edge_bps")
        costs = _finite(candidate.get("estimated_cost_bps"), "estimated_cost_bps")
        confidence = _finite(candidate.get("confidence"), "confidence")
        liquidity = _finite(candidate.get("liquidity_score"), "liquidity_score")
        if costs < 0 or not 0 <= confidence <= 1 or not 0 <= liquidity <= 1:
            raise ValueError("costs must be non-negative; confidence and liquidity in [0, 1]")
        net_edge = edge - costs
        arithmetic_overflow = not isfinite(net_edge)
        if arithmetic_overflow:
            # Preserve a finite, explicitly non-actionable response rather
            # than leaking IEEE-754 Infinity into JSON serialization.
            net_edge = 0.0
        supported_style = style in SUPPORTED_STYLES
        fit = STYLE_REGIME_FIT.get(style, {}).get(regime, 0.0) if supported_style else 0.0
        local_reasons = []
        if arithmetic_overflow:
            local_reasons.append("NET_EDGE_ARITHMETIC_OVERFLOW")
        if not supported_style:
            local_reasons.append("STRATEGY_STYLE_UNSUPPORTED")
        if style == "scalping_research":
            local_reasons.append("RESEARCH_SIMULATION_ONLY")
        if style == "statistical_arbitrage":
            if candidate.get("pair_diagnostics_valid") is not True:
                local_reasons.append("PAIR_DIAGNOSTICS_UNVERIFIED")
            if candidate.get("calibration_holdout_separated") is not True:
                local_reasons.append("PAIR_CALIBRATION_HOLDOUT_NOT_SEPARATED")
            if candidate.get("survivorship_reviewed") is not True:
                local_reasons.append("PAIR_SURVIVORSHIP_REVIEW_MISSING")
        if require_mtf and style in {"trend_following", "momentum", "breakout", "futures_directional", "swing_trading", "intraday_trading"} and candidate.get("multi_timeframe_confirmed") is not True:
            local_reasons.append("MULTI_TIMEFRAME_CONFIRMATION_MISSING")
        if (style == "options_multi_leg" or style in OPTIONS_STRATEGY_STYLES) and asset != "options":
            local_reasons.append("OPTIONS_STRATEGY_REQUIRES_OPTIONS_ASSET")
        if style in OPTIONS_STRATEGY_STYLES and candidate.get("option_legs_valid") is not True:
            local_reasons.append("OPTIONS_LEG_METADATA_UNVERIFIED")
        if style in {"short_call", "covered_call", "protective_put", "collar"} and candidate.get("underlying_coverage_valid") is not True:
            local_reasons.append("OPTIONS_UNDERLYING_COVERAGE_UNVERIFIED")
        if style in {"short_put", "cash_secured_put"} and candidate.get("cash_secured_valid") is not True:
            local_reasons.append("OPTIONS_CASH_COLLATERAL_UNVERIFIED")
        if style == "funding_arbitrage" and asset not in {"crypto", "futures"}:
            local_reasons.append("FUNDING_ARBITRAGE_REQUIRES_FUNDING_INSTRUMENT")
        if style == "ipo_event_driven" and asset != "equity":
            local_reasons.append("IPO_ANALYSIS_REQUIRES_EQUITY_ASSET")
        if style in {"event_driven", "ipo_event_driven"} and candidate.get("event_source_verified") is not True:
            local_reasons.append("EVENT_CONTEXT_SOURCE_UNVERIFIED")
        is_arbitrage = style in {"cross_venue_arbitrage", "calendar_arbitrage", "basis_arbitrage", "funding_arbitrage"}
        quote_reason = None
        if is_arbitrage:
            quote_reason = _arbitrage_quote_evidence(candidate, context, style)
            if quote_reason:
                local_reasons.append(quote_reason)
                edge = costs = net_edge = 0.0
            else:
                edge = candidate["_validated_arbitrage_gross_edge_bps"]
                costs = candidate["_validated_arbitrage_cost_bps"]
                net_edge = candidate["_validated_arbitrage_net_edge_bps"]
        score = round(0.40 * fit + 0.30 * confidence + 0.20 * liquidity + 0.10 * min(max(net_edge, 0) / 20, 1), 6)
        if style == "calendar_arbitrage" and asset not in {"futures", "options"}:
            local_reasons.append("CALENDAR_ARBITRAGE_REQUIRES_DERIVATIVE_ASSET")
        if style == "basis_arbitrage" and asset not in {"futures", "crypto"}:
            local_reasons.append("BASIS_ARBITRAGE_REQUIRES_FUTURES_OR_CRYPTO_ASSET")
        if style == "futures_directional" and asset != "futures":
            local_reasons.append("FUTURES_STRATEGY_REQUIRES_FUTURES_ASSET")
        if candidate.get("risk_approved") is not True:
            local_reasons.append("RISK_NOT_APPROVED")
        if not (is_arbitrage and quote_reason) and net_edge <= min_edge:
            local_reasons.append("NET_EDGE_INSUFFICIENT_AFTER_COSTS")
        if score < min_score:
            local_reasons.append("SUITABILITY_SCORE_BELOW_FLOOR")
        if reasons:
            local_reasons.extend(reasons)
        ranked.append({
            "candidate_index": index, "style": style or None,
            "gross_edge_bps": edge, "estimated_cost_bps": costs,
            "net_edge_bps": round(net_edge, 6),
            "arbitrage_depth_mode": candidate.get("_validated_arbitrage_depth_mode"),
            "arbitrage_direction": candidate.get("_validated_arbitrage_direction"),
            "arbitrage_gross_edge_bps": candidate.get("_validated_arbitrage_gross_edge_bps"),
            "arbitrage_net_edge_bps": candidate.get("_validated_arbitrage_net_edge_bps"),
            "arbitrage_cost_bps": candidate.get("_validated_arbitrage_cost_bps"),
            "arbitrage_funding_edge_bps": candidate.get("_validated_arbitrage_funding_edge_bps"),
            "arbitrage_buy_vwap": candidate.get("_validated_arbitrage_buy_vwap"),
            "arbitrage_sell_vwap": candidate.get("_validated_arbitrage_sell_vwap"),
            "suitability_score": score, "confidence": confidence,
            "status": "NO_TRADE" if local_reasons else "SUITABLE_FOR_REVIEW",
            "reasons": list(dict.fromkeys(local_reasons)),
        })
    ranked.sort(key=lambda item: (item["status"] == "SUITABLE_FOR_REVIEW", item["suitability_score"], item["net_edge_bps"]), reverse=True)
    selected = next((item for item in ranked if item["status"] == "SUITABLE_FOR_REVIEW"), None)
    return {
        "decision": "CANDIDATE_FOR_REVIEW" if selected else "NO_TRADE",
        "selected_candidate_index": selected["candidate_index"] if selected else None,
        "ranked_candidates": ranked, "context_gates": reasons,
        "limitations": [
            "Heuristic score is not a calibrated probability or expected return.",
            "No live prices, news, event feed, exchange rules or broker margin are fetched.",
            "This output never authorizes an order; independent risk and paper-order controls remain mandatory.",
        ],
    }
