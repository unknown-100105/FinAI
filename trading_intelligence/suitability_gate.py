"""Fail-closed suitability gate shared by research and paper-trading workflows.

This module does not generate alpha. It accepts an already estimated edge and
checks whether the evidence and risk envelope permit a candidate to proceed.
All amounts/rates must use consistent units supplied by the caller.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import isfinite
import unicodedata


@dataclass(frozen=True)
class SuitabilityInput:
    strategy_id: str
    observed_at: datetime | None
    evaluated_at: datetime
    max_age_seconds: float
    gross_edge_bps: float
    fee_bps: float
    slippage_bps: float
    other_cost_bps: float = 0.0
    risk_required: float = 0.0
    risk_available: float = 0.0
    required_metadata: tuple[str, ...] = ()
    available_metadata: tuple[str, ...] = ()
    event_context_required: bool = False
    event_context_available: bool = False
    minimum_net_edge_bps: float = 0.0
    kill_switch_active: bool = False
    current_drawdown_percent: float = 0.0
    max_drawdown_percent: float = 100.0
    confidence_score: float | None = None
    minimum_confidence: float = 0.0


@dataclass(frozen=True)
class SuitabilityDecision:
    strategy_id: str
    recommendation: str
    reasons: tuple[str, ...]
    gross_edge_bps: float
    estimated_cost_bps: float
    net_edge_bps: float | None
    evidence_age_seconds: float | None
    risk_required: float
    risk_available: float


def _is_finite_number(value: int | float) -> bool:
    """Check finiteness without leaking OverflowError for unbounded Python ints."""
    try:
        return isfinite(value)
    except OverflowError:
        return False


def _finite_nonnegative(name: str, value: float) -> None:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not _is_finite_number(value) or value < 0):
        raise ValueError(f"{name} must be a finite non-negative number")


def _finite_number(name: str, value: float) -> None:
    """Validate a signed estimate without confusing negative edge with bad input."""
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not _is_finite_number(value)):
        raise ValueError(f"{name} must be a finite number")


def _aware_datetime(name: str, value: datetime) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be a timezone-aware datetime")


def evaluate_suitability(candidate: SuitabilityInput) -> SuitabilityDecision:
    """Return TRADE_CANDIDATE only when every explicit gate is satisfied.

    TRADE_CANDIDATE is a research/paper candidate, never authorization to send
    a live order. Missing timestamps or metadata cause abstention. Drawdown
    limits are inclusive: reaching the configured circuit-breaker threshold
    is sufficient to stop new candidates. Derived arithmetic is checked too:
    finite operands can still overflow when costs are summed or net edge is
    calculated, and such a result must never be serialized as a decision.
    """
    if (not isinstance(candidate.strategy_id, str)
            or not candidate.strategy_id.strip()
            or len(candidate.strategy_id) > 128
            or any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in candidate.strategy_id)):
        raise ValueError("strategy_id must be a non-empty, bounded text identifier without control characters")
    _aware_datetime("evaluated_at", candidate.evaluated_at)
    # JSON adapters may explicitly pass None for omitted optional fields. Keep
    # the dataclass contract intact by applying its documented defaults here;
    # required evidence (edge, costs, risk and timestamps) remains fail-closed.
    other_cost_bps = 0.0 if candidate.other_cost_bps is None else candidate.other_cost_bps
    minimum_net_edge_bps = 0.0 if candidate.minimum_net_edge_bps is None else candidate.minimum_net_edge_bps
    current_drawdown_percent = 0.0 if candidate.current_drawdown_percent is None else candidate.current_drawdown_percent
    max_drawdown_percent = 100.0 if candidate.max_drawdown_percent is None else candidate.max_drawdown_percent
    minimum_confidence = 0.0 if candidate.minimum_confidence is None else candidate.minimum_confidence
    kill_switch_active = False if candidate.kill_switch_active is None else candidate.kill_switch_active

    # Expected gross edge is signed; costs, risk and thresholds are not.
    _finite_number("gross_edge_bps", candidate.gross_edge_bps)
    for name, value in (("max_age_seconds", candidate.max_age_seconds),
                        ("fee_bps", candidate.fee_bps),
                        ("slippage_bps", candidate.slippage_bps),
                        ("other_cost_bps", other_cost_bps),
                        ("risk_required", candidate.risk_required),
                        ("risk_available", candidate.risk_available),
                        ("minimum_net_edge_bps", minimum_net_edge_bps),
                        ("current_drawdown_percent", current_drawdown_percent),
                        ("max_drawdown_percent", max_drawdown_percent),
                        ("minimum_confidence", minimum_confidence)):
        _finite_nonnegative(name, value)

    if current_drawdown_percent > 100 or max_drawdown_percent > 100:
        raise ValueError("drawdown percentages must be between 0 and 100")
    if minimum_confidence > 1:
        raise ValueError("minimum_confidence must be between 0 and 1")
    if candidate.confidence_score is not None:
        _finite_nonnegative("confidence_score", candidate.confidence_score)
        if candidate.confidence_score > 1:
            raise ValueError("confidence_score must be between 0 and 1")

    for name in ("required_metadata", "available_metadata"):
        values = getattr(candidate, name)
        if not isinstance(values, tuple) or any(not isinstance(item, str) or not item.strip() for item in values):
            raise ValueError(f"{name} must be a tuple of non-empty strings")
    if not isinstance(candidate.event_context_required, bool) or not isinstance(candidate.event_context_available, bool):
        raise ValueError("event context flags must be booleans")
    if not isinstance(kill_switch_active, bool):
        raise ValueError("kill_switch_active must be a boolean")

    reasons: list[str] = []
    if kill_switch_active:
        reasons.append("KILL_SWITCH_ACTIVE")
    if current_drawdown_percent >= max_drawdown_percent:
        reasons.append("DRAWDOWN_LIMIT_REACHED")
    age: float | None = None
    if candidate.observed_at is None:
        reasons.append("DATA_TIMESTAMP_MISSING")
    else:
        _aware_datetime("observed_at", candidate.observed_at)
        age = (candidate.evaluated_at - candidate.observed_at).total_seconds()
        if age < 0:
            reasons.append("DATA_TIMESTAMP_IN_FUTURE")
        elif age > candidate.max_age_seconds:
            reasons.append("DATA_STALE")

    missing = sorted(set(candidate.required_metadata) - set(candidate.available_metadata))
    if missing:
        reasons.append("REQUIRED_METADATA_MISSING:" + ",".join(missing))
    if candidate.event_context_required and not candidate.event_context_available:
        reasons.append("REQUIRED_EVENT_CONTEXT_UNAVAILABLE")
    if candidate.risk_required > candidate.risk_available:
        reasons.append("RISK_BUDGET_EXCEEDED")
    # A caller-provided confidence score is not a calibrated probability.
    # A positive floor requires an explicit score; missing scores fail closed.
    if minimum_confidence > 0:
        if candidate.confidence_score is None:
            reasons.append("CONFIDENCE_SCORE_MISSING")
        elif candidate.confidence_score < minimum_confidence:
            reasons.append("CONFIDENCE_BELOW_MINIMUM")

    costs = candidate.fee_bps + candidate.slippage_bps + other_cost_bps
    net = candidate.gross_edge_bps - costs
    if not _is_finite_number(costs) or not _is_finite_number(net):
        raise ValueError("derived edge arithmetic must remain finite")
    if costs >= candidate.gross_edge_bps:
        reasons.append("COSTS_OVERWHELM_GROSS_EDGE")
    if net <= minimum_net_edge_bps:
        reasons.append("NET_EDGE_BELOW_MINIMUM")

    return SuitabilityDecision(
        strategy_id=candidate.strategy_id,
        recommendation="NO_TRADE" if reasons else "TRADE_CANDIDATE",
        reasons=tuple(dict.fromkeys(reasons)),
        gross_edge_bps=candidate.gross_edge_bps,
        estimated_cost_bps=costs,
        net_edge_bps=net if age is not None and "DATA_TIMESTAMP_IN_FUTURE" not in reasons else None,
        evidence_age_seconds=age,
        risk_required=candidate.risk_required,
        risk_available=candidate.risk_available,
    )
