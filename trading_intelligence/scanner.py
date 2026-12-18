"""Deterministic cross-market candidate ranking with portfolio-aware abstention.

The scanner consumes only caller-supplied OHLCV. It does not fetch quotes,
events, news, holdings or broker data and never creates orders.
"""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite, sqrt
from statistics import mean
from typing import Any, Mapping, Sequence

from trading_intelligence.engine import analyze_market

TIMEFRAME_RANK = {
    "1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240,
    "1d": 1440, "1w": 10080, "1mo": 43200,
}
DIRECTIONS = {"LONG", "SHORT"}
MIN_CORRELATION_OBSERVATIONS = 20


def _utc_timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Correlation analysis requires timezone-aware candle timestamps.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Correlation timestamps must be valid ISO-8601.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Correlation timestamps must include a UTC offset.")
    return parsed.astimezone(timezone.utc)


def _return_series(bars: Sequence[Mapping[str, Any]]) -> dict[datetime, float]:
    series: dict[datetime, float] = {}
    previous: tuple[datetime, float] | None = None
    for bar in bars:
        stamp = _utc_timestamp(bar.get("timestamp"))
        close = float(bar["close"])
        if previous is not None:
            prior_stamp, prior_close = previous
            if stamp <= prior_stamp:
                raise ValueError("Correlation candles must be strictly chronological.")
            series[stamp] = close / prior_close - 1.0
        previous = (stamp, close)
    return series


def _pearson(left: Mapping[datetime, float], right: Mapping[datetime, float]) -> tuple[float | None, int]:
    common = sorted(set(left).intersection(right))
    count = len(common)
    if count < MIN_CORRELATION_OBSERVATIONS:
        return None, count
    x = [left[key] for key in common]
    y = [right[key] for key in common]
    x_mean, y_mean = mean(x), mean(y)
    numerator = sum((a - x_mean) * (b - y_mean) for a, b in zip(x, y))
    x_var = sum((a - x_mean) ** 2 for a in x)
    y_var = sum((b - y_mean) ** 2 for b in y)
    denominator = sqrt(x_var * y_var)
    if denominator <= 0:
        return None, count
    return max(-1.0, min(1.0, numerator / denominator)), count


def _abstain(analysis: Mapping[str, Any], reason: str) -> dict[str, Any]:
    result = dict(analysis)
    reasons = list(result.get("no_trade_reasons") or [])
    if reason not in reasons:
        reasons.append(reason)
    result.update({
        "status": "NO_TRADE",
        "recommendation": "NO_TRADE",
        "selected_strategy": None,
        "selected_strategy_id": None,
        "confidence_score": None,
        "risk_sizing": None,
        "no_trade_reasons": reasons,
    })
    return result


def _analysis_payload(
    instrument: Mapping[str, Any],
    *,
    source: str,
    account_equity: float,
    risk_percent: float,
    max_position_percent: float,
    transaction_cost_bps: float,
    slippage_bps: float,
) -> dict[str, Any]:
    return {
        "symbol": instrument["symbol"],
        "asset_class": instrument.get("asset_class", "EQUITY"),
        "timeframe": instrument.get("timeframe", "1d"),
        "source": source,
        "account_equity": account_equity,
        "risk_percent": risk_percent,
        "max_position_percent": max_position_percent,
        "transaction_cost_bps": transaction_cost_bps,
        "slippage_bps": slippage_bps,
        "bars": instrument["bars"],
    }


def scan_markets(payload: Mapping[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Rank a bounded universe and allocate one shared risk/notional budget.

    Positive pairwise correlation is a conservative concentration gate. If
    timestamp alignment or variance is insufficient, correlation is reported
    as unavailable and is not guessed.
    """
    instruments = payload.get("instruments") or []
    if not 2 <= len(instruments) <= 10:
        raise ValueError("Scanner requires between 2 and 10 instruments.")
    symbols = [str(item.get("symbol", "")).strip().upper() for item in instruments]
    if any(not symbol or len(symbol) > 24 for symbol in symbols):
        raise ValueError("Every scanner instrument needs a 1–24 character symbol.")
    if len(set(symbols)) != len(symbols):
        raise ValueError("Scanner symbols must be unique (case-insensitive).")

    source = str(payload.get("source", "user_provided"))
    equity = float(payload.get("account_equity", 100000))
    total_risk = float(payload.get("risk_percent", 1))
    total_cap = float(payload.get("max_position_percent", 20))
    fees = float(payload.get("transaction_cost_bps", 10))
    slippage = float(payload.get("slippage_bps", 15))
    max_positions = int(payload.get("max_active_positions", 3))
    max_correlation = float(payload.get("max_pairwise_correlation", 0.90))
    sector_cap = float(payload.get("max_sector_exposure_percent", 100))
    issuer_cap = float(payload.get("max_issuer_exposure_percent", 100))
    max_drawdown = float(payload.get("max_drawdown_percent", 0))
    current_drawdown_raw = payload.get("current_drawdown_percent")
    current_drawdown = float(current_drawdown_raw) if current_drawdown_raw is not None else None
    kill_switch_active = bool(payload.get("kill_switch_active", False))
    raw_existing = payload.get("existing_exposures")
    existing_exposures_supplied = raw_existing is not None
    existing_exposures: list[dict[str, Any]] = []
    for exposure in raw_existing or []:
        if not isinstance(exposure, Mapping):
            raise ValueError("Existing portfolio exposures must be objects.")
        symbol = str(exposure.get("symbol", "")).strip().upper()
        try:
            market_value = float(exposure.get("market_value"))
        except (TypeError, ValueError):
            raise ValueError("Existing exposure market_value must be a finite non-negative number.") from None
        if not symbol or len(symbol) > 24 or not isfinite(market_value) or not 0 <= market_value <= 1e12:
            raise ValueError("Existing exposure symbol or market_value is outside supported bounds.")
        sector = str(exposure.get("sector") or "").strip()
        issuer = str(exposure.get("issuer") or "").strip()
        if len(sector) > 64 or len(issuer) > 64:
            raise ValueError("Existing exposure sector and issuer labels must be at most 64 characters.")
        existing_exposures.append({
            "symbol": symbol, "market_value": market_value,
            "sector": sector or None, "issuer": issuer or None,
        })
    if not 0 < equity <= 1e12 or not 0 < total_risk <= 2 or not 0 < total_cap <= 100:
        raise ValueError("Scanner equity, risk budget and position cap are outside supported bounds.")
    if not 1 <= max_positions <= 10 or not 0.5 <= max_correlation <= 1:
        raise ValueError("Scanner position count or correlation threshold is outside supported bounds.")
    if not 0 < sector_cap <= 100 or not 0 < issuer_cap <= 100:
        raise ValueError("Sector and issuer exposure caps must be greater than 0 and at most 100 percent.")
    if not 0 <= max_drawdown <= 100 or (
        current_drawdown is not None and not 0 <= current_drawdown <= 100
    ):
        raise ValueError("Portfolio drawdown values must be between 0 and 100 percent.")

    global_block_reasons: list[str] = []
    if kill_switch_active:
        global_block_reasons.append("PORTFOLIO_KILL_SWITCH_ACTIVE")
    if max_drawdown > 0:
        if current_drawdown is None:
            global_block_reasons.append("CURRENT_DRAWDOWN_REQUIRED")
        elif current_drawdown >= max_drawdown:
            global_block_reasons.append("MAX_DRAWDOWN_REACHED")
    if sector_cap < 100:
        if not existing_exposures_supplied:
            global_block_reasons.append("EXISTING_PORTFOLIO_EXPOSURE_REQUIRED")
        elif any(not item["sector"] for item in existing_exposures):
            global_block_reasons.append("EXISTING_SECTOR_CLASSIFICATION_INCOMPLETE")
    if issuer_cap < 100:
        if not existing_exposures_supplied:
            if "EXISTING_PORTFOLIO_EXPOSURE_REQUIRED" not in global_block_reasons:
                global_block_reasons.append("EXISTING_PORTFOLIO_EXPOSURE_REQUIRED")
        elif any(not item["issuer"] for item in existing_exposures):
            global_block_reasons.append("EXISTING_ISSUER_CLASSIFICATION_INCOMPLETE")

    existing_sector_totals: dict[str, float] = {}
    existing_issuer_totals: dict[str, float] = {}
    for item in existing_exposures:
        if item["sector"]:
            key = item["sector"].casefold()
            existing_sector_totals[key] = existing_sector_totals.get(key, 0.0) + item["market_value"]
        if item["issuer"]:
            key = item["issuer"].casefold()
            existing_issuer_totals[key] = existing_issuer_totals.get(key, 0.0) + item["market_value"]

    ranked: list[dict[str, Any]] = []
    returns_by_symbol: dict[str, dict[datetime, float]] = {}
    for instrument, symbol in zip(instruments, symbols):
        base_tf = str(instrument.get("timeframe", "1d"))
        confirmation_tf = instrument.get("confirmation_timeframe")
        confirmation_bars = instrument.get("confirmation_bars")
        if bool(confirmation_tf) != bool(confirmation_bars):
            raise ValueError(f"{symbol}: confirmation timeframe and candles must be supplied together.")
        if confirmation_tf:
            if base_tf not in TIMEFRAME_RANK or confirmation_tf not in TIMEFRAME_RANK:
                raise ValueError(f"{symbol}: unsupported timeframe for confirmation.")
            if TIMEFRAME_RANK[confirmation_tf] <= TIMEFRAME_RANK[base_tf]:
                raise ValueError(f"{symbol}: confirmation timeframe must be higher than the base timeframe.")

        base_payload = _analysis_payload(
            instrument, source=source, account_equity=equity, risk_percent=total_risk,
            max_position_percent=total_cap, transaction_cost_bps=fees, slippage_bps=slippage,
        )
        analysis = analyze_market(base_payload, now=now)
        confirmation = {
            "status": "NOT_PROVIDED",
            "timeframe": None,
            "recommendation": None,
            "selected_strategy_id": None,
            "reason": "No higher-timeframe candles were supplied.",
        }
        if confirmation_bars:
            confirmation_payload = dict(base_payload)
            confirmation_payload["timeframe"] = confirmation_tf
            confirmation_payload["bars"] = confirmation_bars
            confirmation_analysis = analyze_market(confirmation_payload, now=now)
            confirmation = {
                "status": "NOT_EVALUATED_BASE_NO_TRADE",
                "timeframe": confirmation_tf,
                "recommendation": confirmation_analysis["recommendation"],
                "selected_strategy_id": confirmation_analysis["selected_strategy_id"],
                "reason": "Base timeframe abstained; higher timeframe cannot promote it.",
            }
            if analysis["recommendation"] in DIRECTIONS:
                if confirmation_analysis["recommendation"] == analysis["recommendation"]:
                    confirmation.update({
                        "status": "CONFIRMED",
                        "reason": "Higher-timeframe direction agrees with the base-timeframe screen.",
                    })
                else:
                    reason = (
                        "HIGHER_TIMEFRAME_CONFLICT"
                        if confirmation_analysis["recommendation"] in DIRECTIONS
                        else "HIGHER_TIMEFRAME_NO_TRADE"
                    )
                    confirmation.update({
                        "status": "CONFLICT" if reason == "HIGHER_TIMEFRAME_CONFLICT" else "NO_TRADE",
                        "reason": "Higher timeframe did not confirm the base-timeframe direction.",
                    })
                    analysis = _abstain(analysis, reason)

        try:
            returns_by_symbol[symbol] = _return_series(instrument["bars"])
        except (KeyError, TypeError, ValueError):
            returns_by_symbol[symbol] = {}
        ranking_score = analysis.get("confidence_score")
        eligible = analysis["recommendation"] in DIRECTIONS
        ranked.append({
            "symbol": symbol,
            "instrument": instrument,
            "analysis": analysis,
            "pre_portfolio_recommendation": analysis["recommendation"],
            "ranking_score": ranking_score,
            "selection_status": "PENDING" if eligible else "NO_TRADE",
            "selection_reason": "Awaiting portfolio selection." if eligible else (
                "; ".join(analysis.get("no_trade_reasons") or ["Individual analysis abstained."])
            ),
            "multi_timeframe_confirmation": confirmation,
            "correlations": [],
            "risk_control": {"status": "PENDING", "reason": "Awaiting portfolio risk-control evaluation."},
        })

    ranked.sort(key=lambda item: (-(item["ranking_score"] or 0.0), item["symbol"]))
    preliminary_selected: list[dict[str, Any]] = []
    correlation_blocked = 0
    risk_control_blocked = 0
    for item in ranked:
        if item["analysis"]["recommendation"] not in DIRECTIONS:
            continue
        if global_block_reasons:
            for reason in global_block_reasons:
                item["analysis"] = _abstain(item["analysis"], reason)
            item["selection_status"] = "BLOCKED"
            item["selection_reason"] = "Portfolio-level risk controls require abstention: " + ", ".join(global_block_reasons)
            item["risk_control"] = {"status": "BLOCKED", "reason": item["selection_reason"]}
            risk_control_blocked += 1
            continue
        if len(preliminary_selected) >= max_positions:
            item["analysis"] = _abstain(item["analysis"], "MAX_ACTIVE_POSITIONS")
            item["selection_status"] = "BLOCKED"
            item["selection_reason"] = "Maximum concurrent scanner positions reached."
            continue

        blocked_by: str | None = None
        for selected in preliminary_selected:
            correlation, observations = _pearson(
                returns_by_symbol.get(item["symbol"], {}),
                returns_by_symbol.get(selected["symbol"], {}),
            )
            item["correlations"].append({
                "symbol": selected["symbol"],
                "correlation": round(correlation, 6) if correlation is not None else None,
                "observations": observations,
                "status": "COMPUTED" if correlation is not None else "NOT_COMPARABLE",
            })
            if correlation is not None and correlation >= max_correlation:
                blocked_by = selected["symbol"]
                break
        if blocked_by:
            correlation_blocked += 1
            item["analysis"] = _abstain(item["analysis"], "HIGH_POSITIVE_CORRELATION")
            item["selection_status"] = "BLOCKED"
            item["selection_reason"] = (
                f"Positive return correlation with selected {blocked_by} is at or above "
                f"the configured {max_correlation:.2f} threshold."
            )
            continue
        item["selection_status"] = "SELECTED"
        item["selection_reason"] = "Selected within the shared risk budget and correlation gate."
        preliminary_selected.append(item)

    slots = len(preliminary_selected)
    per_position_risk = total_risk / slots if slots else 0.0
    per_position_cap = total_cap / slots if slots else 0.0
    final_selected = 0
    concentration_blocked = 0
    selected_sector_totals: dict[str, float] = {}
    selected_issuer_totals: dict[str, float] = {}
    for item in preliminary_selected:
        final_payload = _analysis_payload(
            item["instrument"], source=source, account_equity=equity,
            risk_percent=per_position_risk, max_position_percent=per_position_cap,
            transaction_cost_bps=fees, slippage_bps=slippage,
        )
        final_analysis = analyze_market(final_payload, now=now)
        if final_analysis["recommendation"] != item["pre_portfolio_recommendation"]:
            item["analysis"] = _abstain(final_analysis, "PORTFOLIO_ALLOCATION_NO_TRADE")
            item["selection_status"] = "BLOCKED"
            item["selection_reason"] = "The shared per-position risk/notional allocation left no valid size."
            item["risk_control"] = {"status": "BLOCKED", "reason": item["selection_reason"]}
        else:
            instrument = item["instrument"]
            sector = str(instrument.get("sector") or "").strip()
            issuer = str(instrument.get("issuer") or "").strip()
            notional = float(final_analysis["risk_sizing"]["position_notional"])
            sector_pct = None
            issuer_pct = None
            risk_reasons: list[str] = []
            if sector_cap < 100:
                if not sector:
                    risk_reasons.append("CANDIDATE_SECTOR_CLASSIFICATION_REQUIRED")
                else:
                    key = sector.casefold()
                    projected = existing_sector_totals.get(key, 0.0) + selected_sector_totals.get(key, 0.0) + notional
                    sector_pct = projected / equity * 100
                    if sector_pct > sector_cap + 1e-9:
                        risk_reasons.append("MAX_SECTOR_EXPOSURE_REACHED")
            elif sector and existing_exposures_supplied:
                key = sector.casefold()
                sector_pct = (existing_sector_totals.get(key, 0.0) + selected_sector_totals.get(key, 0.0) + notional) / equity * 100
            if issuer_cap < 100:
                if not issuer:
                    risk_reasons.append("CANDIDATE_ISSUER_CLASSIFICATION_REQUIRED")
                else:
                    key = issuer.casefold()
                    projected = existing_issuer_totals.get(key, 0.0) + selected_issuer_totals.get(key, 0.0) + notional
                    issuer_pct = projected / equity * 100
                    if issuer_pct > issuer_cap + 1e-9:
                        risk_reasons.append("MAX_ISSUER_EXPOSURE_REACHED")
            elif issuer and existing_exposures_supplied:
                key = issuer.casefold()
                issuer_pct = (existing_issuer_totals.get(key, 0.0) + selected_issuer_totals.get(key, 0.0) + notional) / equity * 100

            if risk_reasons:
                for reason in risk_reasons:
                    final_analysis = _abstain(final_analysis, reason)
                item["analysis"] = final_analysis
                item["selection_status"] = "BLOCKED"
                item["selection_reason"] = "Portfolio concentration controls blocked this candidate: " + ", ".join(risk_reasons)
                item["risk_control"] = {
                    "status": "BLOCKED", "reason": item["selection_reason"],
                    "sector_exposure_percent": round(sector_pct, 6) if sector_pct is not None else None,
                    "issuer_exposure_percent": round(issuer_pct, 6) if issuer_pct is not None else None,
                }
                concentration_blocked += 1
                risk_control_blocked += 1
            else:
                item["analysis"] = final_analysis
                item["selection_status"] = "SELECTED"
                item["selection_reason"] = "Selected; shared risk, notional and configured portfolio exposure controls passed."
                item["risk_control"] = {
                    "status": "PASSED" if (
                        sector_cap < 100 or issuer_cap < 100 or max_drawdown > 0 or kill_switch_active
                    ) else "NOT_CONFIGURED",
                    "reason": "Candidate fits supplied sector/issuer exposure and portfolio drawdown controls.",
                    "sector_exposure_percent": round(sector_pct, 6) if sector_pct is not None else None,
                    "issuer_exposure_percent": round(issuer_pct, 6) if issuer_pct is not None else None,
                }
                if sector:
                    key = sector.casefold()
                    selected_sector_totals[key] = selected_sector_totals.get(key, 0.0) + notional
                if issuer:
                    key = issuer.casefold()
                    selected_issuer_totals[key] = selected_issuer_totals.get(key, 0.0) + notional
                final_selected += 1

    candidates = []
    for item in ranked:
        analysis = item["analysis"]
        candidates.append({
            "symbol": item["symbol"],
            "asset_class": analysis["asset_class"],
            "timeframe": analysis["timeframe"],
            "recommendation": analysis["recommendation"],
            "pre_portfolio_recommendation": item["pre_portfolio_recommendation"],
            "strategy_id": analysis["selected_strategy_id"],
            "ranking_score": item["ranking_score"],
            "score_semantics": "heuristic ranking score; not a probability or expected return",
            "market_regime": analysis["indicators"]["market_regime"],
            "data_quality": analysis["data_quality"],
            "risk_sizing": analysis["risk_sizing"],
            "no_trade_reasons": analysis["no_trade_reasons"],
            "multi_timeframe_confirmation": item["multi_timeframe_confirmation"],
            "portfolio_selection": {
                "status": item["selection_status"],
                "reason": item["selection_reason"],
                "correlations_to_selected": item["correlations"],
            },
            "risk_control": item["risk_control"] if item["risk_control"]["status"] != "PENDING" else {
                "status": "NOT_EVALUATED", "reason": "Individual strategy or data-quality screen abstained before portfolio risk controls."
            },
            "analysis": analysis,
        })

    actionable_before_portfolio = sum(1 for item in ranked if item["pre_portfolio_recommendation"] in DIRECTIONS)
    selected_risk = sum(
        float(item["analysis"]["risk_sizing"]["risk_percent_of_equity"])
        for item in ranked
        if item["selection_status"] == "SELECTED" and item["analysis"]["risk_sizing"]
    )
    return {
        "status": "SCAN_COMPLETE" if final_selected else "NO_TRADE",
        "recommendation": "CANDIDATES_SELECTED" if final_selected else "NO_TRADE",
        "data_source": "SYNTHETIC_DEMO" if source == "synthetic_demo" else "USER_PROVIDED",
        "live_data": False,
        "broker_execution": False,
        "summary": {
            "universe_size": len(ranked),
            "actionable_before_portfolio_constraints": actionable_before_portfolio,
            "selected_count": final_selected,
            "no_trade_or_blocked_count": len(ranked) - final_selected,
            "correlation_blocked_count": correlation_blocked,
            "concentration_blocked_count": concentration_blocked,
            "risk_control_blocked_count": risk_control_blocked,
        },
        "risk_budget_allocation": {
            "total_risk_budget_percent_of_equity": total_risk,
            "selected_risk_budget_percent_of_equity": round(selected_risk, 6),
            "total_position_cap_percent_of_equity": total_cap,
            "per_preliminary_position_risk_budget_percent": round(per_position_risk, 6),
            "per_preliminary_position_cap_percent": round(per_position_cap, 6),
            "max_active_positions": max_positions,
        },
        "portfolio_risk_controls": {
            "status": "BLOCKED" if global_block_reasons else (
                "ACTIVE" if sector_cap < 100 or issuer_cap < 100 or max_drawdown > 0 or kill_switch_active
                else "NOT_CONFIGURED"
            ),
            "kill_switch_active": kill_switch_active,
            "current_drawdown_percent": current_drawdown,
            "max_drawdown_percent": max_drawdown,
            "max_sector_exposure_percent": sector_cap,
            "max_issuer_exposure_percent": issuer_cap,
            "existing_exposures_supplied": existing_exposures_supplied,
            "existing_exposure_count": len(existing_exposures),
            "global_block_reasons": global_block_reasons,
            "exposure_basis": "Gross absolute market value supplied by the caller; no live marks or paper-ledger lookup.",
        },
        "context_availability": {
            "multi_timeframe": "Optional caller-supplied higher-timeframe candles; never fetched automatically.",
            "correlation": "Pearson on aligned caller-supplied close-to-close returns; at least 20 overlapping returns required.",
            "event_news": "UNAVAILABLE: no verified event/news provider is configured.",
            "live_quotes": "UNAVAILABLE: no live market-data provider is configured.",
            "existing_portfolio_exposure": (
                f"SUPPLIED: {len(existing_exposures)} manually entered gross exposures; not fetched from the paper ledger."
                if existing_exposures_supplied else
                "NOT_SUPPLIED: no existing holdings were inferred."
            ),
        },
        "correlation_policy": {
            "positive_correlation_threshold": max_correlation,
            "negative_correlation_is_not_penalized": True,
            "unavailable_correlation": "Reported as NOT_COMPARABLE and not guessed.",
            "limitations": "Correlation is historical and sample-dependent; this is not covariance optimization or a guarantee of diversification.",
        },
        "candidates": candidates,
        "disclaimer": (
            "Research screening only on supplied candles. Ranking scores are uncalibrated heuristics, not probabilities, "
            "expected returns or investment advice. Holdings, drawdown and kill-switch state are caller supplied; "
            "classification gaps fail closed only when a concentration cap is enabled. No live marks are fetched. "
            "No orders are created and brokerage execution remains disabled."
        ),
    }
