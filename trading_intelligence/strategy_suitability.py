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
    # Single-leg strategies are explicit identifiers, not generic multi-leg labels.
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
    # Statistical arbitrage is ranked only when upstream frozen-sample diagnostics
    # explicitly attest to calibration/holdout separation and survivorship review.
    "statistical_arbitrage": {"trending": 0.5, "ranging": 0.85, "volatile": 0.2},
    "market_neutral": {"trending": 0.65, "ranging": 0.8, "volatile": 0.4},
    "hedging": {"trending": 0.6, "ranging": 0.6, "volatile": 1.0},
    "scalping_research": {"trending": 0.4, "ranging": 0.4, "volatile": 0.15},
    # Derivatives remain blocked until upstream contract metadata is explicitly verified.
    # These values only describe regime fit after that independent gate passes.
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
    # Conservative qualitative priors only; these do not model option Greeks,
    # early assignment, margin offsets, expiry calendars or settlement.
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
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be numeric") from None
    if not isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


def _arbitrage_quote_evidence(candidate: Mapping[str, Any], context: Mapping[str, Any], style: str) -> str | None:
    """Require two independently timestamped executable quote snapshots.

    A caller boolean is not evidence of synchronization. Each leg must identify
    its venue and contract, expose a valid bid/ask, and carry a timezone-aware
    observation timestamp. This still cannot authenticate a feed signature.
    """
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
        if any(age < -30 for age in ages):
            return "ARBITRAGE_QUOTE_FUTURE_TIMESTAMP"
        if any(age < 0 or age > max_age for age in ages):
            return "ARBITRAGE_QUOTES_STALE"
        if abs((parsed[0][3] - parsed[1][3]).total_seconds()) > max_skew:
            return "ARBITRAGE_QUOTES_NOT_SYNCHRONIZED"
        # Optional full depth is preferred. Legacy top-of-book size fields remain
        # supported for existing clients, but a supplied depth snapshot is never
        # silently downgraded when malformed or insufficient.
        try:
            desired_quantity = _finite(candidate.get("desired_quantity"), "desired_quantity")
            slippage_bps = _finite(candidate.get("estimated_slippage_bps"), "estimated_slippage_bps")
            if desired_quantity <= 0 or slippage_bps < 0:
                return "ARBITRAGE_EXECUTION_COSTS_INVALID"
            fee_bps = [_finite(item.get("fee_bps"), "quote fee_bps") for item in evidence]
            if any(fee < 0 for fee in fee_bps):
                return "ARBITRAGE_EXECUTION_COSTS_INVALID"
            cost_bps = fee_bps[0] + fee_bps[1] + slippage_bps
            # A top-of-book cross must exist before depth completeness is relevant.
            # This preserves the distinction between no spread and an executable
            # spread whose requested size cannot be filled from the supplied book.
            top_of_book_cross = (
                _finite(evidence[1].get("bid"), "quote bid")
                > _finite(evidence[0].get("ask"), "quote ask")
                or _finite(evidence[0].get("bid"), "quote bid")
                > _finite(evidence[1].get("ask"), "quote ask")
            )
            if not top_of_book_cross:
                return "ARBITRAGE_NO_EXECUTABLE_CROSS_SPREAD"
            has_depth = ["asks" in item or "bids" in item for item in evidence]
            if any(has_depth) and not all("asks" in item and "bids" in item for item in evidence):
                return "ARBITRAGE_ORDER_BOOK_DEPTH_INCOMPLETE"
            if all(has_depth):
                # L2 depth must agree with the quote's L1 snapshot. Otherwise a
                # stale/mixed snapshot could manufacture a cross-venue edge.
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
                    ("BUY_VENUE_A_SELL_VENUE_B", evaluate_two_venue_depth(
                        evidence[0]["asks"], evidence[1]["bids"], desired_quantity)),
                    ("BUY_VENUE_B_SELL_VENUE_A", evaluate_two_venue_depth(
                        evidence[1]["asks"], evidence[0]["bids"], desired_quantity)),
                ]
                # Distinguish an unfillable requested size from a complete
                # depth walk whose economics are erased by costs.  Do not let
                # a theoretical partial-book edge mask insufficient executable
                # quantity on both legs.
                # Only a direction with a positive L1 cross is relevant when
                # deciding whether requested size is fillable. A complete but
                # economically reversed hedge direction must not mask an
                # under-sized positive direction.
                positive_l1 = {
                    "BUY_VENUE_A_SELL_VENUE_B":
                        _finite(evidence[1].get("bid"), "quote bid")
                        > _finite(evidence[0].get("ask"), "quote ask"),
                    "BUY_VENUE_B_SELL_VENUE_A":
                        _finite(evidence[0].get("bid"), "quote bid")
                        > _finite(evidence[1].get("ask"), "quote ask"),
                }
                positive_complete_routes = [
                    (direction, result)
                    for direction, result in directions
                    if positive_l1[direction] and result["complete"]
                ]
                if not positive_complete_routes:
                    return "ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT"
                # A positive L1 route was fully depth-walked, but its VWAP
                # erased the gross edge before fees were applied.
                if not any(
                    result["gross_edge_bps"] is not None
                    and result["gross_edge_bps"] > 0
                    for _, result in positive_complete_routes
                ):
                    return "ARBITRAGE_DEPTH_IMPACT_ERASES_GROSS_EDGE"
                viable = []
                for direction, result in directions:
                    if result["complete"] and result["gross_edge_bps"] is not None:
                        net = result["gross_edge_bps"] - cost_bps
                        viable.append((net, result["gross_edge_bps"], direction, result))
                candidate["_validated_arbitrage_depth_mode"] = "MULTI_LEVEL_VWAP"
            else:
                ask_sizes = [_finite(item.get("ask_size"), "quote ask_size") for item in evidence]
                bid_sizes = [_finite(item.get("bid_size"), "quote bid_size") for item in evidence]
                if any(size < 0 for size in ask_sizes + bid_sizes):
                    return "ARBITRAGE_EXECUTION_COSTS_INVALID"
                ask_0 = _finite(evidence[0].get("ask"), "quote ask")
                ask_1 = _finite(evidence[1].get("ask"), "quote ask")
                bid_0 = _finite(evidence[0].get("bid"), "quote bid")
                bid_1 = _finite(evidence[1].get("bid"), "quote bid")
                directions = [
                    ("BUY_VENUE_A_SELL_VENUE_B", (bid_1 - ask_0) / ask_0 * 10_000, ask_sizes[0], bid_sizes[1]),
                    ("BUY_VENUE_B_SELL_VENUE_A", (bid_0 - ask_1) / ask_1 * 10_000, ask_sizes[1], bid_sizes[0]),
                ]
                positive_cross = any(gross > 0 for _, gross, _, _ in directions)
                viable = [(gross - cost_bps, gross, direction, None)
                          for direction, gross, buy_size, sell_size in directions
                          if gross > 0 and buy_size >= desired_quantity and sell_size >= desired_quantity]
                candidate["_validated_arbitrage_depth_mode"] = "TOP_OF_BOOK_ONLY"
                if not positive_cross:
                    return "ARBITRAGE_NO_EXECUTABLE_CROSS_SPREAD"
        except (ValueError, TypeError, OverflowError, KeyError):
            return "ARBITRAGE_EXECUTION_COSTS_MISSING"
        if not viable:
            return "ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT"
        best = max(viable, key=lambda item: item[0])
        if best[0] <= 0:
            return "ARBITRAGE_NET_EDGE_ERASED_BY_COSTS"
        # Use depth-walk VWAP economics where present; never trust generic
        # caller expected_edge_bps to inflate arbitrage suitability.
        candidate["_validated_arbitrage_net_edge_bps"] = best[0]
        candidate["_validated_arbitrage_gross_edge_bps"] = best[1]
        candidate["_validated_arbitrage_cost_bps"] = cost_bps
        candidate["_validated_arbitrage_direction"] = best[2]
        if best[3] is not None:
            candidate["_validated_arbitrage_buy_vwap"] = (
                best[3]["buy"]["average_price"] if best[2] == "BUY_VENUE_A_SELL_VENUE_B"
                else best[3]["buy"]["average_price"]
            )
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

def rank_strategy_candidates(
    context: Mapping[str, Any],
    candidates: Sequence[Mapping[str, Any]],
    *,
    minimum_net_edge_bps: float = 0.0,
    minimum_score: float = 0.55,
) -> dict[str, Any]:
    """Rank declared strategies; return NO_TRADE unless every safety gate passes.

    Required context: asset_class, regime, data_status, observed_age_seconds,
    max_data_age_seconds. Each candidate needs style, expected_edge_bps,
    estimated_cost_bps, confidence, liquidity_score and risk_approved.
    Scores are transparent heuristic suitability scores, not calibrated
    probabilities. Event/news inputs are intentionally not inferred here.
    """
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
    # Derivative prices are not sufficient to establish a tradable contract.
    # Require explicit upstream validation of the contract master before ranking.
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
            # Compatibility fallback: this value is a caller assertion, not trusted provenance.
            age = _finite(context.get("observed_age_seconds"), "observed_age_seconds")
            if age < 0 or age > max_age:
                reasons.append("MARKET_DATA_STALE_OR_INVALID")
    except (ValueError, TypeError, OverflowError):
        reasons.append("MARKET_DATA_FRESHNESS_MISSING_OR_INVALID")

    ranked = []
    for index, candidate in enumerate(candidates):
        if not isinstance(candidate, Mapping):
            raise ValueError("each candidate must be an object")
        # The quote validator annotates only this per-request copy with its
        # independently derived economics; never mutate caller-owned mappings.
        candidate = dict(candidate)
        style = str(candidate.get("style", "")).strip().lower()
        edge = _finite(candidate.get("expected_edge_bps"), "expected_edge_bps")
        costs = _finite(candidate.get("estimated_cost_bps"), "estimated_cost_bps")
        confidence = _finite(candidate.get("confidence"), "confidence")
        liquidity = _finite(candidate.get("liquidity_score"), "liquidity_score")
        if costs < 0 or not 0 <= confidence <= 1 or not 0 <= liquidity <= 1:
            raise ValueError("costs must be non-negative; confidence and liquidity in [0, 1]")
        net_edge = edge - costs
        supported_style = style in SUPPORTED_STYLES
        # A newly registered strategy must remain visible even before its regime
        # matrix is populated; missing fit evidence is zero, never a dropped candidate.
        fit = STYLE_REGIME_FIT.get(style, {}).get(regime, 0.0) if supported_style else 0.0
        local_reasons = []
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
        # Valid contract metadata does not prove a short option is covered or
        # cash-secured. Require explicit portfolio evidence before human review.
        if style in {"short_call", "covered_call", "protective_put", "collar"}:
            if candidate.get("underlying_coverage_valid") is not True:
                local_reasons.append("OPTIONS_UNDERLYING_COVERAGE_UNVERIFIED")
        if style in {"short_put", "cash_secured_put"}:
            if candidate.get("cash_secured_valid") is not True:
                local_reasons.append("OPTIONS_CASH_COLLATERAL_UNVERIFIED")
        # Funding-rate arbitrage is specific to instruments with a funding
        # mechanism (for example perpetual crypto contracts). A caller-supplied
        # two-quote snapshot cannot make an equity or ETF a funding instrument.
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
                # Invalid quote evidence has no defensible edge or cost
                # estimate. Do not display caller claims as if they were
                # validated arbitrage economics.
                edge = costs = net_edge = 0.0
            else:
                # Apply quote-derived economics only after the quote validator
                # has populated them. Caller-declared edge/costs are never a
                # fallback for an arbitrage candidate.
                edge = candidate["_validated_arbitrage_gross_edge_bps"]
                costs = candidate["_validated_arbitrage_cost_bps"]
                net_edge = candidate["_validated_arbitrage_net_edge_bps"]
        # Suitability score must use the final validated economics. In particular,
        # arbitrage edge is derived from synchronized quotes, depth, fees and
        # slippage above; scoring caller-declared edge first can mis-rank it.
        score = round(
            0.40 * fit
            + 0.30 * confidence
            + 0.20 * liquidity
            + 0.10 * min(max(net_edge, 0) / 20, 1),
            6,
        )
        if style == "funding_arbitrage" and asset != "crypto":
            local_reasons.append("FUNDING_ARBITRAGE_REQUIRES_CRYPTO_ASSET")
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
            "candidate_index": index,
            "style": style or None,
            "gross_edge_bps": edge,
            "estimated_cost_bps": costs,
            "net_edge_bps": round(net_edge, 6),
            "arbitrage_depth_mode": candidate.get("_validated_arbitrage_depth_mode"),
            "arbitrage_direction": candidate.get("_validated_arbitrage_direction"),
            "arbitrage_gross_edge_bps": candidate.get("_validated_arbitrage_gross_edge_bps"),
            "arbitrage_net_edge_bps": candidate.get("_validated_arbitrage_net_edge_bps"),
            "arbitrage_cost_bps": candidate.get("_validated_arbitrage_cost_bps"),
            "arbitrage_buy_vwap": candidate.get("_validated_arbitrage_buy_vwap"),
            "arbitrage_sell_vwap": candidate.get("_validated_arbitrage_sell_vwap"),
            "suitability_score": score,
            "confidence": confidence,
            "status": "NO_TRADE" if local_reasons else "SUITABLE_FOR_REVIEW",
            "reasons": list(dict.fromkeys(local_reasons)),
        })

    ranked.sort(key=lambda item: (item["status"] == "SUITABLE_FOR_REVIEW", item["suitability_score"], item["net_edge_bps"]), reverse=True)
    selected = next((item for item in ranked if item["status"] == "SUITABLE_FOR_REVIEW"), None)
    return {
        "decision": "CANDIDATE_FOR_REVIEW" if selected else "NO_TRADE",
        "selected_candidate_index": selected["candidate_index"] if selected else None,
        "ranked_candidates": ranked,
        "context_gates": reasons,
        "limitations": [
            "Heuristic score is not a calibrated probability or expected return.",
            "No live prices, news, event feed, exchange rules or broker margin are fetched.",
            "This output never authorizes an order; independent risk and paper-order controls remain mandatory.",
        ],
    }
