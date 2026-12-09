"""API for explicit-input correlation-aware portfolio risk diagnostics."""
from __future__ import annotations

from typing import Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from trading_intelligence.correlation_risk import assess_portfolio_volatility

router = APIRouter(prefix="/api/v1/portfolio-risk", tags=["portfolio-risk"])


class CorrelationRiskRequest(BaseModel):
    model_config = {"extra": "forbid"}
    positions: list[dict[str, Any]] = Field(min_length=1, max_length=200)
    correlations: dict[str, dict[str, Any]]
    max_annualized_volatility: Any


@router.post("/correlation-preview")
def correlation_risk_preview(payload: CorrelationRiskRequest) -> dict[str, Any]:
    """Evaluate supplied holdings and optional candidate without creating orders."""
    positions = list(payload.positions)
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
    return result


class ReturnRiskEstimateRequest(BaseModel):
    model_config = {"extra": "forbid"}
    returns: dict[str, list[Any]] = Field(min_length=2, max_length=30)
    periods_per_year: Any = 252
    shrinkage: Any = 0.10


@router.post("/estimate-correlation")
def estimate_correlation(payload: ReturnRiskEstimateRequest) -> dict[str, Any]:
    """Estimate historical risk from aligned, caller-supplied simple returns."""
    from trading_intelligence.correlation_estimation import estimate_return_risk

    try:
        return estimate_return_risk(
            payload.returns,
            periods_per_year=payload.periods_per_year,
            shrinkage=payload.shrinkage,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
