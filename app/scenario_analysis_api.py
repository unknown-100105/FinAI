"""Keyless API for deterministic factor-shock portfolio scenarios."""
from __future__ import annotations

from typing import Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from trading_intelligence.scenario_analysis import run_factor_scenarios

router = APIRouter(prefix="/api/v1/trading-intelligence/scenarios", tags=["Trading Intelligence"])


class FactorPosition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(min_length=1, max_length=32)
    market_value: FiniteFloat = Field(ge=-1e12, le=1e12)
    factor_betas: dict[str, FiniteFloat] = Field(min_length=1, max_length=30)


class FactorShockScenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=60)
    shocks: dict[str, FiniteFloat] = Field(min_length=1, max_length=30)


class FactorScenarioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    positions: list[FactorPosition] = Field(min_length=1, max_length=200)
    scenarios: list[FactorShockScenario] = Field(min_length=1, max_length=20)


@router.post("/factor-shocks")
def factor_shock_scenarios(request: FactorScenarioRequest) -> dict[str, Any]:
    try:
        return run_factor_scenarios(
            [position.model_dump() for position in request.positions],
            [scenario.model_dump() for scenario in request.scenarios],
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
