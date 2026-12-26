"""Feature-flagged API for the isolated DAG stress-propagation research engine."""
from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, FiniteFloat

from research.portfolio_risk.propagation import run_propagation

router = APIRouter(prefix="/api/v1/research/portfolio-risk", tags=["research"])


def enabled() -> bool:
    return os.environ.get("FINAI_ENABLE_DAG_STRESS_PROPAGATION", "").strip().lower() in {
        "1", "true", "yes"
    }


class PropagationNode(BaseModel):
    model_config = {"extra": "forbid"}
    id: str = Field(min_length=1, max_length=80)
    value: FiniteFloat = Field(ge=0, le=1_000_000_000_000)


class PropagationEdge(BaseModel):
    model_config = {"extra": "forbid"}
    source: str = Field(min_length=1, max_length=80)
    target: str = Field(min_length=1, max_length=80)
    transmission_percent: FiniteFloat = Field(ge=0, le=100)
    relation: str = Field(default="exposure", min_length=1, max_length=80)


class PropagationRequest(BaseModel):
    model_config = {"extra": "forbid"}
    scenario_name: str = Field(default="Graph propagation", min_length=1, max_length=80)
    nodes: list[PropagationNode] = Field(min_length=1, max_length=100)
    edges: list[PropagationEdge] = Field(default_factory=list, max_length=500)
    direct_shocks: dict[str, FiniteFloat] = Field(default_factory=dict, max_length=100)


@router.post("/propagate")
def propagate(payload: PropagationRequest) -> dict[str, Any]:
    if not enabled():
        raise HTTPException(
            status_code=404,
            detail={"code": "FEATURE_DISABLED", "feature": "dag_stress_propagation"},
        )
    try:
        result = run_propagation(
            nodes=[node.model_dump() for node in payload.nodes],
            edges=[edge.model_dump() for edge in payload.edges],
            direct_shocks=payload.direct_shocks,
            scenario_name=payload.scenario_name,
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
            "Research-only graph stress propagation using user-supplied topology and coefficients. "
            "It is not causal discovery, an empirically calibrated systemic-risk estimate, or a forecast."
        ),
    }
