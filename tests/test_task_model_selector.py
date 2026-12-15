import pytest

from llm.task_model_selector import recommend_engine


def test_recommended_profile_uses_deterministic_risk_engine_without_provider():
    result = recommend_engine("risk")
    assert result["profile"] == "recommended"
    assert result["selected_engine"] == "deterministic_risk_budget"
    assert result["status"] == "RECOMMENDED"
    assert result["weights_downloaded_to_client"] is False


def test_forecast_defaults_to_baseline_not_deep_model():
    result = recommend_engine("forecast")
    assert result["selected_engine"] == "statistical_baseline"
    assert result["benchmark_evidence"] == "NOT_MEASURED"


def test_explanation_degrades_explicitly_without_hosted_inference():
    result = recommend_engine("explanation")
    assert result["status"] == "DEGRADED_NO_PROVIDER"
    assert result["selected_engine"] == "unavailable"


def test_hosted_specialist_is_only_selected_when_configured():
    result = recommend_engine("explanation", hosted_inference_available=True)
    assert result["status"] == "RECOMMENDED"
    assert result["selected_engine"] == "evidence_grounded_response"


def test_offline_profile_never_claims_hosted_sentiment():
    result = recommend_engine("sentiment", "offline", hosted_inference_available=True)
    assert result["status"] == "DEGRADED_NO_PROVIDER"
    assert result["selected_engine"] == "unavailable"


@pytest.mark.parametrize("task,profile", [("unknown", "recommended"), ("risk", "turbo")])
def test_unknown_task_or_profile_rejected(task, profile):
    with pytest.raises(ValueError):
        recommend_engine(task, profile)


def test_recommendation_exposes_consistent_availability_contract():
    assert recommend_engine("risk")["availability"] == "READY"
    assert recommend_engine("explanation")["availability"] == "DEGRADED_TEMPLATE_ONLY"
    assert recommend_engine("sentiment", "offline", hosted_inference_available=True)["availability"] == "OFFLINE_ONLY"


@pytest.mark.parametrize(
    "task,engine",
    [
        ("strategy_suitability", "deterministic_multi_factor_ranker"),
        ("options", "deterministic_option_payoff_and_greeks"),
        ("arbitrage", "deterministic_executable_net_edge_gate"),
        ("backtest", "chronological_backtest_validation"),
    ],
)
def test_trading_specialist_tasks_have_keyless_deterministic_recommendations(task, engine):
    result = recommend_engine(task)
    assert result["status"] == "RECOMMENDED"
    assert result["selected_engine"] == engine
    assert result["hosted_inference_required"] is False
    assert result["weights_downloaded_to_client"] is False


def test_event_context_abstains_without_configured_provider():
    result = recommend_engine("event_context")
    assert result["status"] == "DEGRADED_NO_PROVIDER"
    assert result["selected_engine"] == "unavailable"
    assert result["availability"] == "UNAVAILABLE"


def test_research_profile_does_not_promote_trading_research_to_live_authority():
    result = recommend_engine("arbitrage", "research")
    assert result["selected_engine"] == "deterministic_executable_net_edge_gate"
    assert "Research models require leakage-safe" in result["limitations"][1]


def test_volatility_selects_descriptive_statistical_baseline_without_provider():
    result = recommend_engine("volatility")
    assert result["selected_engine"] == "sample_and_ewma_realized_volatility_estimators"
    assert result["model_family"] == "Statistical Forecasting"
    assert result["status"] == "RECOMMENDED"
    assert result["hosted_inference_required"] is False
    assert result["benchmark_evidence"] == "NOT_MEASURED"
