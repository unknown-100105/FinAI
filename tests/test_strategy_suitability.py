from datetime import datetime, timedelta, timezone
import pytest

from trading_intelligence.strategy_suitability import rank_strategy_candidates


def context(**overrides):
    value = {
        "asset_class": "equity", "regime": "trending", "data_status": "VALID",
        "observed_age_seconds": 10, "max_data_age_seconds": 60,
    }
    value.update(overrides)
    return value


def candidate(**overrides):
    value = {
        "style": "trend_following", "expected_edge_bps": 30,
        "estimated_cost_bps": 5, "confidence": 0.8,
        "liquidity_score": 0.9, "risk_approved": True,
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


@pytest.mark.parametrize("observed_at,reason", [
    ((datetime.now(timezone.utc) - timedelta(seconds=120)).isoformat(), "MARKET_DATA_STALE_OR_INVALID"),
    ((datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat(), "MARKET_DATA_FRESHNESS_UNVERIFIED"),
    ("2026-12-08T12:00:00", "MARKET_DATA_FRESHNESS_MISSING_OR_INVALID"),
    ("not-a-timestamp", "MARKET_DATA_FRESHNESS_MISSING_OR_INVALID"),
])
def test_observation_timestamp_overrides_caller_age_assertion(observed_at, reason):
    result = rank_strategy_candidates(
        context(observed_at=observed_at, observed_age_seconds=1), [candidate()]
    )
    assert result["decision"] == "NO_TRADE"
    assert reason in result["ranked_candidates"][0]["reasons"]


def test_fresh_observation_timestamp_is_accepted():
    observed_at = datetime.now(timezone.utc).isoformat()
    result = rank_strategy_candidates(
        context(observed_at=observed_at, observed_age_seconds=9999), [candidate()]
    )
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"


def test_costs_overwhelm_edge_and_risk_denial_force_no_trade():
    result = rank_strategy_candidates(
        context(),
        [candidate(expected_edge_bps=8, estimated_cost_bps=9), candidate(risk_approved=False)],
    )
    assert result["decision"] == "NO_TRADE"
    by_style = {item["candidate_index"]: item for item in result["ranked_candidates"]}
    assert "NET_EDGE_INSUFFICIENT_AFTER_COSTS" in by_style[0]["reasons"]
    assert "RISK_NOT_APPROVED" in by_style[1]["reasons"]


def test_scalping_is_explicitly_research_only():
    result = rank_strategy_candidates(context(), [candidate(style="scalping_research")])
    assert result["ranked_candidates"][0]["status"] == "NO_TRADE"
    assert "RESEARCH_SIMULATION_ONLY" in result["ranked_candidates"][0]["reasons"]


def test_unknown_strategy_is_retained_as_explicit_no_trade():
    result = rank_strategy_candidates(context(), [candidate(style="mystery")])
    assert result["decision"] == "NO_TRADE"
    assert len(result["ranked_candidates"]) == 1
    item = result["ranked_candidates"][0]
    assert item["style"] == "mystery"
    assert item["status"] == "NO_TRADE"
    assert "STRATEGY_STYLE_UNSUPPORTED" in item["reasons"]


@pytest.mark.parametrize("payload", [
    {"confidence": True}, {"liquidity_score": float("nan")}, {"estimated_cost_bps": -1},
])
def test_malformed_candidate_values_rejected(payload):
    with pytest.raises(ValueError):
        rank_strategy_candidates(context(), [candidate(**payload)])


def test_score_threshold_can_force_abstention():
    result = rank_strategy_candidates(context(), [candidate()], minimum_score=0.99)
    assert result["decision"] == "NO_TRADE"
    assert "SUITABILITY_SCORE_BELOW_FLOOR" in result["ranked_candidates"][0]["reasons"]


def test_futures_candidates_require_verified_contract_metadata():
    candidate_futures = candidate(style="futures_directional")
    blocked = rank_strategy_candidates(context(asset_class="futures"), [candidate_futures])
    assert blocked["decision"] == "NO_TRADE"
    assert "DERIVATIVE_CONTRACT_METADATA_UNVERIFIED" in blocked["ranked_candidates"][0]["reasons"]

    allowed_for_review = rank_strategy_candidates(
        context(asset_class="futures", contract_metadata_valid=True),
        [candidate_futures],
    )
    assert allowed_for_review["decision"] == "CANDIDATE_FOR_REVIEW"


def test_options_multi_leg_candidates_require_verified_contract_metadata():
    options_candidate = candidate(style="options_multi_leg")
    blocked = rank_strategy_candidates(context(asset_class="options"), [options_candidate])
    assert blocked["decision"] == "NO_TRADE"
    assert "DERIVATIVE_CONTRACT_METADATA_UNVERIFIED" in blocked["ranked_candidates"][0]["reasons"]

    allowed_for_review = rank_strategy_candidates(
        context(asset_class="options", contract_metadata_valid=True),
        [options_candidate],
    )
    assert allowed_for_review["decision"] == "CANDIDATE_FOR_REVIEW"


def test_options_strategy_cannot_be_ranked_for_cash_equity_context():
    result = rank_strategy_candidates(context(asset_class="equity"), [candidate(style="options_multi_leg")])
    assert result["decision"] == "NO_TRADE"
    assert "OPTIONS_STRATEGY_REQUIRES_OPTIONS_ASSET" in result["ranked_candidates"][0]["reasons"]


@pytest.mark.parametrize("asset,style", [
    ("futures", "futures_directional"),
    ("options", "options_multi_leg"),
])
@pytest.mark.parametrize("regime", ["trending", "ranging", "volatile"])
def test_derivative_styles_are_ranked_across_supported_regimes(asset, style, regime):
    result = rank_strategy_candidates(
        context(asset_class=asset, regime=regime, contract_metadata_valid=True),
        [candidate(style=style)],
    )
    assert len(result["ranked_candidates"]) == 1
    assert result["ranked_candidates"][0]["style"] == style
    assert result["ranked_candidates"][0]["status"] == "SUITABLE_FOR_REVIEW"


def test_derivative_style_mismatch_is_retained_as_no_trade_not_dropped():
    result = rank_strategy_candidates(context(asset_class="equity"), [
        candidate(style="futures_directional"),
        candidate(style="options_multi_leg"),
    ])
    assert [item["style"] for item in result["ranked_candidates"]] == [
        "futures_directional", "options_multi_leg"
    ]
    assert result["decision"] == "NO_TRADE"
    assert all(item["status"] == "NO_TRADE" for item in result["ranked_candidates"])


def test_every_supported_style_is_retained_even_without_regime_fit_entry(monkeypatch):
    from trading_intelligence import strategy_suitability as module

    monkeypatch.setitem(module.STYLE_REGIME_FIT, "options_multi_leg", {})
    result = rank_strategy_candidates(
        context(asset_class="options", contract_metadata_valid=True),
        [candidate(style="options_multi_leg")],
    )
    assert len(result["ranked_candidates"]) == 1
    assert result["ranked_candidates"][0]["style"] == "options_multi_leg"
    assert result["ranked_candidates"][0]["suitability_score"] == 0.30 * 0.8 + 0.20 * 0.9 + 0.10 * 1.0
