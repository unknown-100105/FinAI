"""Feature-flagged API for the cyclic stress research solver.

This endpoint is an algebraic sensitivity tool with user-assumed exposures. It is
not a causal model, forecast, or calibrated systemic-risk estimate.
"""
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, FiniteFloat

from research.portfolio_risk.cyclic_propagation import run_cyclic_propagation

router = APIRouter(
    prefix="/api/v1/research/portfolio-risk/cyclic",
    tags=["research"],
)


def enabled() -> bool:
    return os.environ.get("FINAI_ENABLE_CYCLIC_STRESS_PROPAGATION", "").strip().lower() in {
        "1", "true", "yes"
    }


class CyclicNode(BaseModel):
    model_config = {"extra": "forbid"}
    id: str = Field(min_length=1, max_length=80)
    value: FiniteFloat = Field(ge=0, le=1_000_000_000_000)


class CyclicEdge(BaseModel):
    model_config = {"extra": "forbid"}
    source: str = Field(min_length=1, max_length=80)
    target: str = Field(min_length=1, max_length=80)
    transmission_percent: FiniteFloat = Field(ge=0, le=100)
    relation: str = Field(default="exposure", min_length=1, max_length=80)


class CyclicPropagationRequest(BaseModel):
    model_config = {"extra": "forbid"}
    scenario_name: str = Field(default="Cyclic graph propagation", min_length=1, max_length=80)
    nodes: list[CyclicNode] = Field(min_length=1, max_length=100)
    edges: list[CyclicEdge] = Field(default_factory=list, max_length=500)
    direct_shocks: dict[str, FiniteFloat] = Field(default_factory=dict)
    max_iterations: int = Field(default=500, strict=True, ge=1, le=1000)
    tolerance_percent: FiniteFloat = Field(default=0.000001, ge=0.000000001, le=0.001)


@router.post("/propagate")
def propagate_cyclic(payload: CyclicPropagationRequest) -> dict[str, Any]:
    if not enabled():
        raise HTTPException(
            status_code=404,
            detail={"code": "FEATURE_DISABLED", "feature": "cyclic_stress_propagation"},
        )
    try:
        result = run_cyclic_propagation(
            nodes=[node.model_dump() for node in payload.nodes],
            edges=[edge.model_dump() for edge in payload.edges],
            direct_shocks=payload.direct_shocks,
            scenario_name=payload.scenario_name,
            max_iterations=payload.max_iterations,
            tolerance_percent=payload.tolerance_percent,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "INVALID_SCENARIO", "message": str(exc)},
        ) from None
    return {
        "status": "SIMULATED",
        "analysis": result,
        "disclaimer": (
            "Research-only cyclic graph sensitivity using user-supplied topology and coefficients. "
            "It is not causal discovery, an empirically calibrated systemic-risk estimate, or a forecast."
        ),
    }
