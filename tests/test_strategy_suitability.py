import pytest

from trading_intelligence.strategy_suitability import rank_strategy_candidates


def context(**overrides):
    value = {
        "asset_class": "equity",
        "regime": "trending",
        "data_status": "VALID",
        "observed_age_seconds": 10,
        "max_data_age_seconds": 60,
    }
    value.update(overrides)
    return value


def candidate(**overrides):
    value = {
        "style": "trend_following",
        "expected_edge_bps": 30,
        "estimated_cost_bps": 5,
        "confidence": 0.8,
        "liquidity_score": 0.9,
        "risk_approved": True,
    }
    value.update(overrides)
    return value


def test_ranks_suitable_candidate_but_never_calls_it_an_order():
    result = rank_strategy_candidates(context(), [candidate()])
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"
    assert result["selected_candidate_index"] == 0
    assert result["ranked_candidates"][0]["status"] == "SUITABLE_FOR_REVIEW"
    assert "order" in result["limitations"][-1].lower()


@pytest.mark.parametrize("changes,reason", [
    ({"data_status": "STALE"}, "MARKET_DATA_NOT_VALID"),
    ({"observed_age_seconds": 61}, "MARKET_DATA_STALE_OR_INVALID"),
    ({"observed_age_seconds": None}, "MARKET_DATA_FRESHNESS_MISSING_OR_INVALID"),
    ({"regime": "unknown"}, "MARKET_REGIME_UNKNOWN"),
    ({"asset_class": "unlisted"}, "ASSET_CLASS_UNSUPPORTED_OR_UNKNOWN"),
])
def test_global_data_and_context_gates_force_no_trade(changes, reason):
    result = rank_strategy_candidates(context(**changes), [candidate()])
    assert result["decision"] == "NO_TRADE"
    assert reason in result["ranked_candidates"][0]["reasons"]


def test_costs_overwhelm_edge_and_risk_denial_force_no_trade():
    result = rank_strategy_candidates(
        context(),
        [candidate(expected_edge_bps=8, estimated_cost_bps=9), candidate(risk_approved=False)],
    )
    assert result["decision"] == "NO_TRADE"
    assert "NET_EDGE_INSUFFICIENT_AFTER_COSTS" in result["ranked_candidates"][0]["reasons"]
    assert "RISK_NOT_APPROVED" in result["ranked_candidates"][1]["reasons"]


def test_scalping_is_explicitly_research_only():
    result = rank_strategy_candidates(context(), [candidate(style="scalping_research")])
    assert result["ranked_candidates"][0]["status"] == "NO_TRADE"
    assert "RESEARCH_SIMULATION_ONLY" in result["ranked_candidates"][0]["reasons"]


def test_unknown_strategy_is_not_silently_ranked():
    result = rank_strategy_candidates(context(), [candidate(style="mystery")])
    assert result["decision"] == "NO_TRADE"
    assert result["ranked_candidates"] == []


@pytest.mark.parametrize("payload", [
    {"confidence": True},
    {"liquidity_score": float("nan")},
    {"estimated_cost_bps": -1},
])
def test_malformed_candidate_values_rejected(payload):
    with pytest.raises(ValueError):
        rank_strategy_candidates(context(), [candidate(**payload)])


def test_score_threshold_can_force_abstention():
    result = rank_strategy_candidates(context(), [candidate()], minimum_score=0.99)
    assert result["decision"] == "NO_TRADE"
    assert "SUITABILITY_SCORE_BELOW_FLOOR" in result["ranked_candidates"][0]["reasons"]
