from datetime import datetime, timedelta, timezone

import pytest

from trading_intelligence.suitability_gate import SuitabilityInput, evaluate_suitability


NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


def candidate(**changes):
    values = dict(
        strategy_id="swing_breakout",
        observed_at=NOW - timedelta(seconds=30),
        evaluated_at=NOW,
        max_age_seconds=60,
        gross_edge_bps=80,
        fee_bps=5,
        slippage_bps=10,
        other_cost_bps=5,
        risk_required=50,
        risk_available=100,
        required_metadata=("currency", "contract_multiplier"),
        available_metadata=("currency", "contract_multiplier"),
    )
    values.update(changes)
    return SuitabilityInput(**values)


def test_candidate_passes_only_when_all_gates_pass():
    result = evaluate_suitability(candidate())
    assert result.recommendation == "TRADE_CANDIDATE"
    assert result.net_edge_bps == 60
    assert result.estimated_cost_bps == 20
    assert result.reasons == ()


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"observed_at": None}, "DATA_TIMESTAMP_MISSING"),
        ({"observed_at": NOW - timedelta(seconds=61)}, "DATA_STALE"),
        ({"observed_at": NOW + timedelta(seconds=1)}, "DATA_TIMESTAMP_IN_FUTURE"),
        ({"available_metadata": ("currency",)}, "REQUIRED_METADATA_MISSING:contract_multiplier"),
        ({"risk_required": 101}, "RISK_BUDGET_EXCEEDED"),
        ({"event_context_required": True}, "REQUIRED_EVENT_CONTEXT_UNAVAILABLE"),
        ({"gross_edge_bps": 20}, "COSTS_OVERWHELM_GROSS_EDGE"),
        ({"minimum_net_edge_bps": 60}, "NET_EDGE_BELOW_MINIMUM"),
    ],
)
def test_any_failed_gate_abstains(changes, reason):
    result = evaluate_suitability(candidate(**changes))
    assert result.recommendation == "NO_TRADE"
    assert reason in result.reasons


def test_naive_timestamps_are_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        evaluate_suitability(candidate(observed_at=datetime(2026, 12, 14, 11, 59)))


@pytest.mark.parametrize("field", ["fee_bps", "risk_required", "max_age_seconds"])
def test_invalid_numeric_inputs_are_rejected(field):
    with pytest.raises(ValueError, match="finite and non-negative"):
        evaluate_suitability(candidate(**{field: -1}))
