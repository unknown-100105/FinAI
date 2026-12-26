"""API for explicit-input correlation-aware portfolio risk diagnostics."""
from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from math import isfinite
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from trading_intelligence.correlation_risk import assess_portfolio_volatility
from trading_intelligence.correlation_guard import screen_correlated_exposure

router = APIRouter(prefix="/api/v1/portfolio-risk", tags=["portfolio-risk"])


class CorrelationRiskRequest(BaseModel):
    model_config = {"extra": "forbid"}
    positions: list[dict[str, Any]] = Field(min_length=1, max_length=200)
    correlations: dict[str, dict[str, Any]]
    max_annualized_volatility: Any
    observed_at: str | None = None
    max_data_age_seconds: Any = 300
    max_absolute_correlation: Any | None = None
    correlation_observed_at: str | None = None
    max_correlation_age_seconds: Any = 300


@router.post("/correlation-preview")
def correlation_risk_preview(payload: CorrelationRiskRequest) -> dict[str, Any]:
    """Evaluate supplied holdings and optional candidate without creating orders."""
    positions = list(payload.positions)
    portfolio_symbols = [position.get("symbol") for position in positions]
    allowed_position_keys = {"symbol", "weight", "annualized_volatility", "candidate"}
    for index, position in enumerate(positions):
        unknown = set(position) - allowed_position_keys
        if unknown:
            raise HTTPException(
                status_code=422,
                detail=f"position {index} contains unsupported fields: {', '.join(sorted(unknown))}",
            )
        if "candidate" in position and not isinstance(position["candidate"], bool):
            raise HTTPException(
                status_code=422,
                detail=f"position {index} candidate marker must be a boolean",
            )
    candidate_flags = [
        index for index, position in enumerate(positions)
        if position.get("candidate") is True
    ]
    # A candidate is represented by exactly one final row. Silently treating an
    # earlier candidate marker as an existing holding could produce a misleading
    # preview and bypass the intended candidate-included decision.
    if candidate_flags and candidate_flags != [len(positions) - 1]:
        raise HTTPException(
            status_code=422,
            detail="candidate must be marked on exactly one final position",
        )
    candidate = None
    if candidate_flags:
        candidate = positions.pop()
        candidate.pop("candidate", None)
    try:
        result = assess_portfolio_volatility(
            positions,
            payload.correlations,
            max_annualized_volatility=payload.max_annualized_volatility,
            candidate=candidate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    result["preview_only"] = True
    result["orders_created"] = 0
    result["live_execution"] = False
    no_trade_reasons: list[str] = []
    if result.get("decision") == "NO_TRADE" and result.get("reason"):
        no_trade_reasons.append(result["reason"])
    if candidate is None:
        result["freshness"] = "NOT_APPLICABLE_EXISTING_HOLDINGS_ONLY"
    else:
        max_age = payload.max_data_age_seconds
        if isinstance(max_age, bool):
            raise HTTPException(status_code=422, detail="max_data_age_seconds must be numeric, not boolean")
        try:
            max_age = float(max_age)
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="max_data_age_seconds must be numeric") from None
        if not isfinite(max_age) or not 0 < max_age <= 86400:
            raise HTTPException(status_code=422, detail="max_data_age_seconds must be in (0, 86400]")
        result["max_data_age_seconds"] = max_age
        if payload.observed_at is None:
            result["freshness"] = "UNVERIFIED_TIMESTAMP_NOT_SUPPLIED"
            result["decision"] = "NO_TRADE"
            result["reason"] = "MARKET_DATA_FRESHNESS_UNVERIFIED"
            no_trade_reasons.append("MARKET_DATA_FRESHNESS_UNVERIFIED")
        else:
            try:
                observed = datetime.fromisoformat(payload.observed_at.replace("Z", "+00:00"))
            except (TypeError, ValueError):
                raise HTTPException(status_code=422, detail="observed_at must be an ISO-8601 timestamp") from None
            if observed.tzinfo is None or observed.utcoffset() is None:
                raise HTTPException(status_code=422, detail="observed_at must include a timezone offset")
            age = (datetime.now(timezone.utc) - observed.astimezone(timezone.utc)).total_seconds()
            if age < -30:
                raise HTTPException(status_code=422, detail="observed_at is too far in the future")
            result["observed_at"] = payload.observed_at
            result["data_age_seconds"] = round(max(0.0, age), 3)
            if age > max_age:
                result["freshness"] = "STALE"
                result["decision"] = "NO_TRADE"
                result["reason"] = "MARKET_DATA_STALE_OR_MISSING"
                no_trade_reasons.append("MARKET_DATA_STALE_OR_MISSING")
            else:
                result["freshness"] = "RECENT_CALLER_ASSERTION"
    if payload.max_absolute_correlation is not None:
        # Reuse the same explicit, caller-supplied correlation snapshot for a
        # pairwise concentration screen. Missing pairs fail closed in the
        # guard; no absent coefficient is imputed as zero.
        symbols = portfolio_symbols
        matrix = [
            [payload.correlations.get(left, {}).get(right) for right in symbols]
            for left in symbols
        ]
        try:
            pairwise = screen_correlated_exposure(
                symbols, matrix,
                max_absolute_correlation=payload.max_absolute_correlation,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        result["pairwise_correlation_screen"] = pairwise
        if pairwise["status"] == "NO_TRADE":
            no_trade_reasons.append("PAIRWISE_CORRELATION_LIMIT")

        # Correlation estimates are a separate data product from the
        # candidate quote. A fresh candidate timestamp must never make an
        # old covariance snapshot appear fresh.
        correlation_max_age = payload.max_correlation_age_seconds
        if isinstance(correlation_max_age, bool):
            raise HTTPException(status_code=422, detail="max_correlation_age_seconds must be numeric, not boolean")
        try:
            correlation_max_age = float(correlation_max_age)
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="max_correlation_age_seconds must be numeric") from None
        if not isfinite(correlation_max_age) or not 0 < correlation_max_age <= 86400:
            raise HTTPException(status_code=422, detail="max_correlation_age_seconds must be in (0, 86400]")
        result["max_correlation_age_seconds"] = correlation_max_age
        if payload.correlation_observed_at is None:
            result["correlation_freshness"] = "UNVERIFIED_TIMESTAMP_NOT_SUPPLIED"
            no_trade_reasons.append("CORRELATION_FRESHNESS_UNVERIFIED")
        else:
            try:
                correlation_observed = datetime.fromisoformat(payload.correlation_observed_at.replace("Z", "+00:00"))
            except (TypeError, ValueError):
                raise HTTPException(status_code=422, detail="correlation_observed_at must be an ISO-8601 timestamp") from None
            if correlation_observed.tzinfo is None or correlation_observed.utcoffset() is None:
                raise HTTPException(status_code=422, detail="correlation_observed_at must include a timezone offset")
            correlation_age = (datetime.now(timezone.utc) - correlation_observed.astimezone(timezone.utc)).total_seconds()
            if correlation_age < -30:
                raise HTTPException(status_code=422, detail="correlation_observed_at is too far in the future")
            result["correlation_observed_at"] = payload.correlation_observed_at
            result["correlation_data_age_seconds"] = round(max(0.0, correlation_age), 3)
            if correlation_age > correlation_max_age:
                result["correlation_freshness"] = "STALE"
                no_trade_reasons.append("CORRELATION_ESTIMATES_STALE")
            else:
                result["correlation_freshness"] = "RECENT_CALLER_ASSERTION"
    if no_trade_reasons:
        # Preserve every independent abstention cause. A later correlation
        # screen must not overwrite an earlier stale-data or risk-limit reason.
        result["decision"] = "NO_TRADE"
        result["reason"] = no_trade_reasons[0]
        result["no_trade_reasons"] = list(dict.fromkeys(no_trade_reasons))
    result["freshness_is_authenticated"] = False
    return result


class ReturnRiskEstimateRequest(BaseModel):
    model_config = {"extra": "forbid"}
    returns: dict[str, list[Any]] = Field(min_length=2, max_length=30)
    periods_per_year: Any = 252
    shrinkage: Any = 0.10
    observed_at: str | None = None
    max_data_age_seconds: Any = 300


@router.post("/estimate-correlation")
def estimate_correlation(payload: ReturnRiskEstimateRequest) -> dict[str, Any]:
    """Estimate historical risk from aligned, caller-supplied simple returns."""
    from trading_intelligence.correlation_estimation import estimate_return_risk

    try:
        result = estimate_return_risk(
            payload.returns,
            periods_per_year=payload.periods_per_year,
            shrinkage=payload.shrinkage,
        )
        max_age = payload.max_data_age_seconds
        if isinstance(max_age, bool):
            raise ValueError("max_data_age_seconds must be numeric, not boolean")
        try:
            max_age = float(max_age)
        except (TypeError, ValueError):
            raise ValueError("max_data_age_seconds must be numeric") from None
        if not isfinite(max_age) or not 0 < max_age <= 86400:
            raise ValueError("max_data_age_seconds must be finite and in (0, 86400]")
        if payload.observed_at is None:
            result["freshness"] = "UNVERIFIED_TIMESTAMP_NOT_SUPPLIED"
            result["decision"] = "NO_TRADE"
            result["reason"] = "MARKET_DATA_FRESHNESS_UNVERIFIED"
            result["freshness_warning"] = "Caller-supplied returns have no observation timestamp; do not use this estimate to authorize orders."
        else:
            observed = datetime.fromisoformat(payload.observed_at.replace("Z", "+00:00"))
            if observed.tzinfo is None or observed.utcoffset() is None:
                raise ValueError("observed_at must include a timezone offset")
            age = (datetime.now(timezone.utc) - observed.astimezone(timezone.utc)).total_seconds()
            if age < -30:
                raise ValueError("observed_at is too far in the future")
            if age > max_age:
                result["freshness"] = "STALE"
                result["decision"] = "NO_TRADE"
                result["reason"] = "MARKET_DATA_STALE_OR_MISSING"
                result["freshness_warning"] = "The supplied return snapshot exceeds max_data_age_seconds; treat this estimate as stale."
            else:
                result["freshness"] = "RECENT_CALLER_ASSERTION"
                result["decision"] = "REVIEW_ONLY"
                result["reason"] = "FRESHNESS_IS_NOT_AUTHENTICATED"
                result["freshness_warning"] = "Timestamp freshness is caller-asserted, not authenticated feed provenance."
            result["observed_at"] = payload.observed_at
            result["data_age_seconds"] = round(max(0.0, age), 3)
        result["max_data_age_seconds"] = max_age
        result["preview_only"] = True
        result["orders_created"] = 0
        result["live_execution"] = False
        return result
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
