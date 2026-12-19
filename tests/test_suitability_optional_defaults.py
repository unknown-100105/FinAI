from datetime import datetime, timezone

from trading_intelligence.suitability_gate import SuitabilityInput, evaluate_suitability


def test_optional_none_values_use_documented_defaults():
    now = datetime.now(timezone.utc)
    decision = evaluate_suitability(SuitabilityInput(
        strategy_id="swing_breakout",
        observed_at=now,
        evaluated_at=now,
        max_age_seconds=60,
        gross_edge_bps=100,
        fee_bps=1,
        slippage_bps=1,
        other_cost_bps=None,
        risk_required=1,
        risk_available=4,
        required_metadata=(),
        available_metadata=(),
        event_context_required=False,
        event_context_available=False,
        minimum_net_edge_bps=None,
        kill_switch_active=None,
        current_drawdown_percent=None,
        max_drawdown_percent=None,
        confidence_score=None,
        minimum_confidence=None,
    ))

    assert decision.recommendation == "TRADE_CANDIDATE"
    assert decision.reasons == ()
    assert decision.estimated_cost_bps == 2
    assert decision.net_edge_bps == 98


def test_explicit_risk_and_freshness_failures_still_abstain_with_optional_defaults():
    now = datetime.now(timezone.utc)
    decision = evaluate_suitability(SuitabilityInput(
        strategy_id="swing_breakout",
        observed_at=now,
        evaluated_at=now,
        max_age_seconds=60,
        gross_edge_bps=100,
        fee_bps=1,
        slippage_bps=1,
        other_cost_bps=None,
        risk_required=5,
        risk_available=4,
        required_metadata=("contract_multiplier",),
        available_metadata=(),
        event_context_required=False,
        event_context_available=False,
        minimum_net_edge_bps=None,
        kill_switch_active=None,
        current_drawdown_percent=None,
        max_drawdown_percent=None,
        minimum_confidence=None,
    ))

    assert decision.recommendation == "NO_TRADE"
    assert "RISK_BUDGET_EXCEEDED" in decision.reasons
    assert "REQUIRED_METADATA_MISSING:contract_multiplier" in decision.reasons
