"""Keyless target-weight rebalancing API."""
from __future__ import annotations
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, FiniteFloat
from portfolio.rebalance import plan_rebalance

router = APIRouter(tags=["portfolio"])

class RebalancePosition(BaseModel):
    model_config = {"extra": "forbid"}
    name: str = Field(min_length=1, max_length=80)
    quantity: FiniteFloat = Field(ge=0, le=1_000_000_000)
    current_price: FiniteFloat = Field(gt=0, le=1_000_000_000)

class RebalanceCostAssumptions(BaseModel):
    model_config = {"extra": "forbid"}
    commission_bps: FiniteFloat = Field(default=0, ge=0, le=1000)
    slippage_bps: FiniteFloat = Field(default=0, ge=0, le=1000)
    sell_tax_bps: FiniteFloat = Field(default=0, ge=0, le=1000)


class RebalancePlanRequest(BaseModel):
    model_config = {"extra": "forbid"}
    assets: list[RebalancePosition] = Field(min_length=1, max_length=100)
    target_weights: dict[str, FiniteFloat] = Field(min_length=1, max_length=100)
    cost_assumptions: RebalanceCostAssumptions = Field(default_factory=RebalanceCostAssumptions)

@router.post("/api/v1/portfolio/rebalance-plan")
def rebalance_plan(payload: RebalancePlanRequest) -> dict:
    try:
        result = plan_rebalance(
            [asset.model_dump() for asset in payload.assets],
            payload.target_weights,
            payload.cost_assumptions.model_dump(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"status": "PLANNED", "result": result, "disclaimer": result["disclaimer"]}
