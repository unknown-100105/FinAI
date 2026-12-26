"""Local research API for FinAI's causal-risk lab.

The default implementation uses a fixed, explicitly assumed linear structural
model and caller-supplied samples. It does not fetch market data, establish
causal identification, or produce validated market forecasts.
"""
from __future__ import annotations

from typing import Any

import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, FiniteFloat

from causal_risk.consensus import build_consensus_graph
from causal_risk.discovery import notears_linear
from causal_risk.dynamic_discovery import discover_lagged_graph
from causal_risk.engine import graph_snapshot, run_counterfactual
from causal_risk.research_graph import validate_research_graph
from causal_risk.stability import assess_discovery_stability
from causal_risk.tail_scenarios import generate_tail_scenarios

router = APIRouter(prefix="/api/v1/causal-risk", tags=["causal-risk-research"])

MAX_ROWS = 5_000
MAX_VARIABLES = 100
MAX_CELLS = 250_000


def _validate_samples(samples: list[list[float]]) -> np.ndarray:
    values = np.asarray(samples, dtype=float)
    if values.ndim != 2 or values.shape[0] < 8 or values.shape[1] < 2:
        raise ValueError("samples must be a rectangular matrix with at least 8 rows and 2 variables")
    if values.shape[0] > MAX_ROWS or values.shape[1] > MAX_VARIABLES:
        raise ValueError("samples exceed the configured row or variable limit")
    if values.size > MAX_CELLS:
        raise ValueError("samples exceed the configured 250000-cell limit")
    if not np.isfinite(values).all():
        raise ValueError("samples contain non-finite values")
    return values


class CounterfactualRequest(BaseModel):
    model_config = {"extra": "forbid"}
    shock: dict[str, FiniteFloat] = Field(default_factory=dict, max_length=5)
    allocation: dict[str, FiniteFloat] = Field(
        default_factory=lambda: {"equity": 55, "debt": 30, "gold": 10, "cash": 5},
        max_length=4,
    )
    include_tail_scenarios: bool = False
    use_empirical_tail_dependence: bool = False
    tail_distribution: str = Field(default="gaussian", pattern="^(gaussian|student_t_copula)$")
    tail_degrees_of_freedom: FiniteFloat = Field(default=5.0, gt=2.0, le=30.0)


class DiscoveryRequest(BaseModel):
    model_config = {"extra": "forbid"}
    samples: list[list[FiniteFloat]] = Field(min_length=8, max_length=MAX_ROWS)
    lambda1: FiniteFloat = Field(default=0.02, ge=0, le=2)
    threshold: FiniteFloat = Field(default=0.10, ge=0, le=2)


class DynamicDiscoveryRequest(BaseModel):
    model_config = {"extra": "forbid"}
    samples: list[list[FiniteFloat]] = Field(min_length=10, max_length=MAX_ROWS)
    lags: int = Field(default=1, ge=1, le=8)
    alpha: FiniteFloat = Field(default=1.0, gt=0, le=100)
    threshold: FiniteFloat = Field(default=0.08, ge=0, le=2)


class DiscoveryGraphRequest(BaseModel):
    model_config = {"extra": "forbid"}
    samples: list[list[FiniteFloat]] = Field(min_length=10, max_length=MAX_ROWS)
    node_ids: list[str] | None = Field(default=None, min_length=2, max_length=MAX_VARIABLES)
    lambda1: FiniteFloat = Field(default=0.02, ge=0, le=2)
    threshold: FiniteFloat = Field(default=0.10, ge=0, le=2)
    lags: int = Field(default=1, ge=1, le=8)
    alpha: FiniteFloat = Field(default=1.0, gt=0, le=100)


class StabilityRequest(BaseModel):
    model_config = {"extra": "forbid"}
    samples: list[list[FiniteFloat]] = Field(min_length=24, max_length=MAX_ROWS)
    node_ids: list[str] = Field(min_length=2, max_length=MAX_VARIABLES)
    windows: int = Field(default=4, ge=2, le=6)
    window_fraction: FiniteFloat = Field(default=0.60, gt=0, le=0.90)
    lambda1: FiniteFloat = Field(default=0.02, ge=0, le=2)
    threshold: FiniteFloat = Field(default=0.10, ge=0, le=2)
    lags: int = Field(default=1, ge=1, le=8)
    alpha: FiniteFloat = Field(default=1.0, gt=0, le=100)
    stable_frequency: FiniteFloat = Field(default=0.75, ge=0.5, le=1.0)


class TailScenarioRequest(BaseModel):
    model_config = {"extra": "forbid"}
    shock: dict[str, FiniteFloat] = Field(min_length=1, max_length=MAX_VARIABLES)
    draws: int = Field(default=256, ge=8, le=5000)
    seed: int = Field(default=42, ge=0, le=10_000_000)
    correlation: list[list[FiniteFloat]] | None = None
    distribution: str = Field(default="student_t_copula", pattern="^(gaussian|student_t_copula)$")
    degrees_of_freedom: FiniteFloat = Field(default=5.0, gt=2.0, le=30.0)


class ResearchGraphGateRequest(BaseModel):
    model_config = {"extra": "forbid"}
    nodes: list[str] = Field(min_length=2, max_length=MAX_VARIABLES)
    edges: list[dict[str, Any]] = Field(max_length=500)
    min_selection_frequency: FiniteFloat = Field(default=0.75, ge=0.5, le=1.0)
    require_sign_consistency: FiniteFloat = Field(default=0.90, ge=0.5, le=1.0)
    approved: bool = False


@router.get("/graph")
def get_graph() -> dict[str, Any]:
    return graph_snapshot()


@router.get("/architecture")
def get_architecture() -> dict[str, Any]:
    return {
        "status": "CAUSAL_RESEARCH_BASELINE",
        "engine": "Linear structural causal model over an explicit, assumed graph",
        "components": {
            "notears_linear": "IMPLEMENTED_RESEARCH_BASELINE",
            "lagged_discovery": "RIDGE_TEMPORAL_SCREENING_NOT_FULL_DYNOTEARS",
            "structural_model": "FIXED_LINEAR_SCM_WITH_ASSUMED_COEFFICIENTS",
            "temporal_gnn": "OPTIONAL_TORCH_RESEARCH_MODULE_NOT_CONNECTED_TO_DEFAULT_LAB",
            "gflownet": "RESEARCH_MODULE_NOT_TRAINED_OR_CONNECTED_TO_DEFAULT_LAB",
        },
        "market_data": "NOT_CONFIGURED_IN_THIS_LOCAL_LAB",
        "causal_identification_established": False,
        "market_prediction_validated": False,
        "production_eligible": False,
    }


@router.post("/counterfactual")
def run_counterfactual_api(request: CounterfactualRequest) -> dict[str, Any]:
    tail_dependence = {
        "requested_empirical": bool(request.use_empirical_tail_dependence),
        "used_empirical": False,
        "status": "NOT_REQUESTED" if not request.use_empirical_tail_dependence else "UNAVAILABLE",
        "reason": (
            "No market-data provider is wired into this local Causal Risk Lab. "
            "Use the caller-supplied correlation field on /tail-scenarios or provide "
            "a validated dataset through the discovery endpoints."
            if request.use_empirical_tail_dependence else None
        ),
    }
    try:
        result = run_counterfactual(
            request.shock,
            request.allocation,
            include_tail_scenarios=request.include_tail_scenarios,
            tail_correlation=None,
            tail_distribution=request.tail_distribution,
            tail_degrees_of_freedom=float(request.tail_degrees_of_freedom),
        )
        return {
            **result,
            "tail_dependence": tail_dependence,
            "disclaimer": (
                "Research-only counterfactual simulation over a fixed, assumed linear graph. "
                "It is not a forecast, empirically identified causal effect, or investment recommendation."
            ),
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/discover/notears")
def discover_notears_api(request: DiscoveryRequest) -> dict[str, Any]:
    try:
        values = _validate_samples(request.samples)
        return notears_linear(values, lambda1=float(request.lambda1), threshold=float(request.threshold))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/discover/dynamic")
def discover_dynamic_api(request: DynamicDiscoveryRequest) -> dict[str, Any]:
    try:
        values = _validate_samples(request.samples)
        return discover_lagged_graph(
            values,
            lags=request.lags,
            alpha=float(request.alpha),
            threshold=float(request.threshold),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/discover/graph")
def discover_graph_api(request: DiscoveryGraphRequest) -> dict[str, Any]:
    try:
        values = _validate_samples(request.samples)
        if request.node_ids is not None:
            node_ids = [item.strip() for item in request.node_ids]
            if len(node_ids) != values.shape[1]:
                raise ValueError("node_ids length must match the sample variable count")
            if any(not item for item in node_ids) or len(set(node_ids)) != len(node_ids):
                raise ValueError("node_ids must be non-empty and unique")
        else:
            node_ids = [f"var_{index}" for index in range(values.shape[1])]

        note = notears_linear(values, lambda1=float(request.lambda1), threshold=float(request.threshold))
        dynamic = discover_lagged_graph(
            values, lags=request.lags, alpha=float(request.alpha), threshold=float(request.threshold)
        )
        contemporaneous_edges = []
        for source_index, row in enumerate(note["adjacency"]):
            for target_index, weight in enumerate(row):
                numeric_weight = float(weight)
                if numeric_weight:
                    contemporaneous_edges.append({
                        "source": node_ids[source_index],
                        "target": node_ids[target_index],
                        "weight": round(numeric_weight, 6),
                        "lag": 0,
                        "modality": "NOTEARS-linear",
                    })
        temporal_edges = [
            {
                **edge,
                "source": node_ids[edge["source"]],
                "target": node_ids[edge["target"]],
                "modality": "DYNOTEARS-style-temporal-ridge",
            }
            for edge in dynamic["edges"]
        ]
        return {
            "status": "research_graph_ready",
            "n_samples": int(values.shape[0]),
            "n_variables": int(values.shape[1]),
            "node_ids": node_ids,
            "contemporaneous": {
                "method": note["method"],
                "status": note["status"],
                "acyclicity": note["acyclicity"],
                "optimizer": note.get("optimizer"),
                "edges": contemporaneous_edges,
            },
            "temporal": {
                "method": dynamic["method"],
                "status": dynamic["status"],
                "lags": dynamic["lags"],
                "edges": temporal_edges,
            },
            "semantics": (
                "Research discovery combines a contemporaneous NOTEARS-style linear baseline "
                "with lagged Ridge screening. It does not establish causal identification."
            ),
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/discover/stability")
def discover_stability_api(request: StabilityRequest) -> dict[str, Any]:
    try:
        values = _validate_samples(request.samples)
        if len(request.node_ids) != values.shape[1]:
            raise ValueError("node_ids length must match the sample variable count")
        if len(set(request.node_ids)) != len(request.node_ids) or any(not item.strip() for item in request.node_ids):
            raise ValueError("node_ids must be non-empty and unique")
        return assess_discovery_stability(
            values,
            request.node_ids,
            windows=request.windows,
            window_fraction=float(request.window_fraction),
            lambda1=float(request.lambda1),
            threshold=float(request.threshold),
            lags=request.lags,
            alpha=float(request.alpha),
            stable_frequency=float(request.stable_frequency),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/tail-scenarios")
def generate_tail_scenarios_api(request: TailScenarioRequest) -> dict[str, Any]:
    try:
        return generate_tail_scenarios(
            request.shock,
            draws=request.draws,
            seed=request.seed,
            correlation=request.correlation,
            distribution=request.distribution,
            degrees_of_freedom=float(request.degrees_of_freedom),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/discover/graph/validate")
def validate_discovered_graph_api(request: ResearchGraphGateRequest) -> dict[str, Any]:
    try:
        return validate_research_graph(
            request.nodes,
            request.edges,
            min_selection_frequency=float(request.min_selection_frequency),
            require_sign_consistency=float(request.require_sign_consistency),
            approved=request.approved,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/research-status")
def research_status() -> dict[str, Any]:
    return {
        "status": "FINAI_CAUSAL_RESEARCH_STACK",
        "production_eligible": False,
        "components": {
            "linear_scm": "research_implemented",
            "notears": "bounded_linear_research_baseline",
            "dynamic_discovery": "lagged_ridge_screening_baseline",
            "stability": "research_implemented",
            "consensus": "research_implemented",
            "gflownet": "separate_optional_research_prototype_not_trained",
            "temporal_gnn": "separate_optional_torch_research_module",
        },
        "limits": [
            "The default graph and coefficients are assumptions.",
            "Caller-supplied samples require source, timestamp, units, frequency and leakage review.",
            "Lagged discovery is not the full constrained DYNOTEARS algorithm.",
            "The local application does not automatically fetch market proxy data for this lab.",
            "No production forecasts, investment advice or live orders are produced.",
        ],
    }
