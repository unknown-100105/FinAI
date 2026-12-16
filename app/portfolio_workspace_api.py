"""Local API for the manually maintained Portfolio workspace.

All holdings and marks are user-entered. This API is not a brokerage,
bank-account or live-price connector.
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter, HTTPException, Path as PathParam
from pydantic import BaseModel, Field, FiniteFloat, StrictBool, field_validator

from portfolio.workspace_store import PortfolioWorkspaceError, PortfolioWorkspaceStore
from portfolio.workspace_analytics import summarize_manual_holdings

router = APIRouter(prefix="/api/v1/portfolio/workspace", tags=["portfolio-workspace"])


class PortfolioHoldingPayload(BaseModel):
    model_config = {"extra": "forbid"}

    name: str = Field(min_length=1, max_length=80)
    quantity: FiniteFloat = Field(gt=0, le=1_000_000_000)
    current_price: FiniteFloat = Field(ge=0, le=1_000_000_000)
    # Total position cost basis, not per-unit cost.
    cost_basis: FiniteFloat | None = Field(default=None, ge=0, le=1_000_000_000_000)
    sector: str | None = Field(default=None, max_length=80)
    asset_class: str | None = Field(default=None, max_length=80)

    @field_validator("quantity", "current_price", "cost_basis", mode="before")
    @classmethod
    def reject_boolean_amounts(cls, value):
        if isinstance(value, bool):
            raise ValueError("Portfolio numeric fields must be numbers, not booleans.")
        return value

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized or any(ord(char) < 32 for char in normalized):
            raise ValueError("Asset / ticker name must be non-empty and contain no control characters.")
        return normalized

    @field_validator("sector", "asset_class")
    @classmethod
    def normalize_optional_classification(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            return None
        if any(ord(char) < 32 for char in normalized):
            raise ValueError("Classification labels cannot contain control characters.")
        if normalized.casefold() == "unclassified":
            raise ValueError("Classification labels cannot use the reserved label Unclassified.")
        return normalized


class PortfolioClearRequest(BaseModel):
    model_config = {"extra": "forbid"}
    confirm: StrictBool


def _store() -> PortfolioWorkspaceStore:
    return PortfolioWorkspaceStore(
        Path(os.environ.get("FINAI_PORTFOLIO_DB", "data/portfolio_workspace.sqlite3"))
    )


@router.get("/holdings")
def list_workspace_holdings():
    holdings = _store().list_holdings()
    return {
        "status": "READY",
        "mode": "LOCAL_USER_MAINTAINED",
        "holdings": holdings,
        "holding_count": len(holdings),
        "live_prices": False,
        "broker_connected": False,
        "disclaimer": "Holdings and marks are user supplied. No account, broker or live-price source is connected.",
    }


@router.get("/summary")
def summarize_workspace_holdings():
    """Aggregate the local manual holdings without implying live or broker data."""
    holdings = _store().list_holdings()
    try:
        return summarize_manual_holdings(holdings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.post("/holdings")
def create_workspace_holding(payload: PortfolioHoldingPayload):
    try:
        holding = _store().add_holding(payload.model_dump())
    except PortfolioWorkspaceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {
        "status": "CREATED",
        "holding": holding,
        "live_prices": False,
        "disclaimer": "The holding was saved locally using user-supplied values.",
    }


@router.put("/holdings/{holding_id}")
def update_workspace_holding(
    holding_id: int = PathParam(gt=0),
    payload: PortfolioHoldingPayload = ...,
):
    try:
        holding = _store().update_holding(holding_id, payload.model_dump())
    except PortfolioWorkspaceError as exc:
        status_code = 404 if "not found" in str(exc).lower() else 422
        raise HTTPException(status_code=status_code, detail=str(exc)) from None
    return {"status": "UPDATED", "holding": holding, "live_prices": False}


@router.delete("/holdings/{holding_id}")
def delete_workspace_holding(holding_id: int = PathParam(gt=0)):
    try:
        _store().delete_holding(holding_id)
    except PortfolioWorkspaceError as exc:
        status_code = 404 if "not found" in str(exc).lower() else 422
        raise HTTPException(status_code=status_code, detail=str(exc)) from None
    return {"status": "DELETED", "holding_id": holding_id}


@router.post("/holdings/clear")
def clear_workspace_holdings(payload: PortfolioClearRequest):
    if payload.confirm is not True:
        raise HTTPException(status_code=400, detail="Explicit confirm=true is required to clear all portfolio holdings.")
    removed = _store().clear_holdings()
    return {
        "status": "CLEARED",
        "deleted_count": removed,
        "message": "Only the local manual Portfolio workspace holdings were cleared. Paper-trading history was not changed.",
    }
