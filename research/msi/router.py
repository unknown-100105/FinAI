"""Minimum-sufficient-intelligence route planner (isolated research candidate).

This module plans a capability-sufficient route without executing tools, models,
retrievers, financial actions, or provider calls.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


class RouteUnavailable(ValueError):
    """Raised when no route satisfies the requested capability and budget limits."""


@dataclass(frozen=True)
class RouteSpec:
    route_id: str
    capabilities: frozenset[str]
    cost_units: int
    latency_ms: int
    local_only: bool

    def __post_init__(self) -> None:
        if not isinstance(self.route_id, str) or not self.route_id.strip():
            raise ValueError("route_id must be non-empty")
        if not isinstance(self.capabilities, frozenset) or not self.capabilities:
            raise ValueError("capabilities must be a non-empty frozenset")
        if any(not isinstance(c, str) or not c.strip() or c != c.strip() for c in self.capabilities):
            raise ValueError("capabilities must be non-empty trimmed strings")
        if any(not isinstance(value, int) or isinstance(value, bool) or value < 0 for value in (self.cost_units, self.latency_ms)):
            raise ValueError("cost and latency estimates must be non-negative integers")
        if not isinstance(self.local_only, bool):
            raise TypeError("local_only must be bool")


@dataclass(frozen=True)
class TaskProfile:
    required_capabilities: frozenset[str]
    allow_cloud: bool = False
    max_cost_units: int | None = None
    max_latency_ms: int | None = None
    safety_sensitive: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.required_capabilities, str):
            raise TypeError("required_capabilities must be a collection, not a string")
        normalized = frozenset(self.required_capabilities)
        if not normalized or any(not isinstance(c, str) or not c.strip() for c in normalized):
            raise ValueError("required_capabilities must contain non-empty strings")
        normalized = frozenset(c.strip() for c in normalized)
        if not normalized:
            raise Value ValueError("required_capabilities must contain non-empty strings")
        object.__setattr__(self, "required_capabilities", normalized)
        if not isinstance(self.allow_cloud, bool) or not isinstance(self.safety_sensitive, bool):
            raise TypeError("allow_cloud and safety_sensitive must be bool")
        for label, value in (("max_cost_units", self.max_cost_units), ("max_latency_ms", self.max_latency_ms)):
            if value is not None and (not isinstance(value, int) or isinstance(value, bool) or value < 0):
                raise ValueError(f"{label} must be a non-negative integer or None")


@dataclass(frozen=True)
class RoutePlan:
    route_id: str
    provided_capabilities: frozenset[str]
    cost_units: int
    estimated_latency_ms: int
    local_only: bool
    verification_steps: tuple[str, ...]


DEFAULT_ROUTES: tuple[RouteSpec, ...] = (
    RouteSpec("deterministic_math", frozenset({"calculation", "validation", "local"}), 0, 1, True),
    RouteSpec("lexical_search", frozenset({"retrieval", "evidence", "local"}), 0, 5, True),
    RouteSpec("hybrid_search", frozenset({"retrieval", "evidence", "semantic", "local"}), 1, 25, True),
    RouteSpec("statistical_analysis", frozenset({"statistics", "calculation", "local"}), 1, 10, True),
    RouteSpec("causal_simulation", frozenset({"causal", "simulation", "calculation", "local"}), 2, 50, True),
    RouteSpec("local_generation", frozenset({"generation", "synthesis", "multilingual", "local"}), 3, 250, True),
    RouteSpec("local_retrieval_synthesis", frozenset({"retrieval", "evidence", "generation", "synthesis", "local"}), 4, 350, True),
    RouteSpec("local_hybrid_synthesis", frozenset({"retrieval", "evidence", "semantic", "generation", "synthesis", "local"}), 5, 450, True),
    RouteSpec("local_causal_synthesis", frozenset({"causal", "simulation", "generation", "synthesis", "local"}), 5, 600, True),
    RouteSpec("cloud_generation", frozenset({"generation", "synthesis", "multilingual", "cloud"}), 6, 500, False),
    RouteSpec("cloud_retrieval_synthesis", frozenset({"retrieval", "evidence", "generation", "synthesis", "cloud"}), 6, 700, False),
    RouteSpec("cloud_causal_synthesis", frozenset({"causal", "simulation", "generation", "synthesis", "cloud"}), 7, 900, False),
)


def _verification_steps(profile: TaskProfile, route: RouteSpec) -> tuple[str, ...]:
    steps: list[str] = []
    if "evidence" in route.capabilities:
        steps.append("Verify source relevance, provenance, and freshness.")
    if "generation" in route.capabilities:
        steps.append("Check generated claims against available evidence and known limits.")
    if "causal" in route.capabilities:
        steps.append("Review causal assumptions and sensitivity; do not treat scenarios as forecasts.")
    if profile.safety_sensitive:
        steps.append("Apply policy checks and human review before any consequential use.")
    return tuple(steps)


def select_route(profile: TaskProfile, routes: Iterable[RouteSpec] = DEFAULT_ROUTES) -> RoutePlan:
    """Select the least estimated-cost route meeting all requirements and limits."""
    candidates = []
    required = profile.required_capabilities
    for route in routes:
        if not isinstance(route, RouteSpec):
            raise TypeError("routes must contain RouteSpec instances")
        if not required.issubset(route.capabilities):
            continue
        if not profile.allow_cloud and not route.local_only:
            continue
        if profile.max_cost_units is not None and route.cost_units > profile.max_cost_units:
            continue
        if profile.max_latency_ms is not None and route.latency_ms > profile.max_latency_ms:
            continue
        candidates.append(route)

    if not candidates:
        requested = ", ".join(sorted(required))
        raise RouteUnavailable(f"No route satisfies capabilities: {requested}")

    selected = min(candidates, key=lambda route: (route.cost_units, route.latency_ms, route.route_id))
    return RoutePlan(
        route_id=selected.route_id,
        provided_capabilities=selected.capabilities,
        cost_units=selected.cost_units,
        estimated_latency_ms=selected.latency_ms,
        local_only=selected.local_only,
        verification_steps=_verification_steps(profile, selected),
    )
