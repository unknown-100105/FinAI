import pytest

from finai_intelligence.model_selection import PROFILES, TASKS, select_engine


def test_all_registered_tasks_have_primary_and_validation_contracts():
    assert len(TASKS) == 14
    for task, spec in TASKS.items():
        assert spec["primary"]
        assert spec["validation"]
        assert isinstance(spec["alternatives"], list)


def test_balanced_profile_is_recommended_default_and_deterministic_for_risk():
    result = select_engine("risk_sizing")
    assert result["profile"] == "BALANCED"
    assert result["profile_label"] == "Recommended / Best for Me"
    assert result["selected_engine"] == "DETERMINISTIC_RULE_ENGINE"
    assert result["live_trading_enabled"] is False
    assert result["hardware_policy"]["client_model_downloads"] is False


def test_hosted_llm_only_used_for_multilingual_explanation_when_available():
    unavailable = select_engine("multilingual_explanation")
    available = select_engine("multilingual_explanation", hosted_provider_available=True)
    assert unavailable["availability"] == "DEGRADED_TEMPLATE_ONLY"
    assert unavailable["selected_engine"] == "EVIDENCE_GROUNDED_TEMPLATE"
    assert available["selected_engine"] == "HOSTED_MULTILINGUAL_LLM"
    assert "deterministic values" in available["reason"]


@pytest.mark.parametrize("profile", list(PROFILES))
def test_profiles_preserve_task_safety_boundary(profile):
    result = select_engine("risk_sizing", profile)
    assert result["selected_engine"] == "DETERMINISTIC_RULE_ENGINE"
    assert result["live_trading_enabled"] is False


def test_offline_profile_never_selects_remote_language_model():
    result = select_engine("multilingual_explanation", "OFFLINE", hosted_provider_available=True)
    assert result["selected_engine"] == "EVIDENCE_GROUNDED_TEMPLATE"
    assert result["availability"] == "OFFLINE_ONLY"


@pytest.mark.parametrize("task,profile", [("unknown", "BALANCED"), ("RISK_SIZING", "UNKNOWN")])
def test_unknown_task_or_profile_fails_closed(task, profile):
    with pytest.raises(ValueError):
        select_engine(task, profile)


def test_api_exposes_selection_and_rejects_unknown_task():
    from app.trading_intelligence_api import trading_model_selection

    result = trading_model_selection("risk_sizing", "BALANCED")
    assert result["selected_engine"] == "DETERMINISTIC_RULE_ENGINE"
    with pytest.raises(Exception):
        trading_model_selection("unknown", "BALANCED")


def test_api_does_not_accept_caller_asserted_provider_health():
    import inspect
    from app.trading_intelligence_api import trading_model_selection

    assert "hosted_provider_available" not in inspect.signature(trading_model_selection).parameters
    result = trading_model_selection("multilingual_explanation", "BALANCED")
    assert result["availability"] == "DEGRADED_TEMPLATE_ONLY"
    assert result["selected_engine"] == "EVIDENCE_GROUNDED_TEMPLATE"


def test_selection_exposes_auditable_tradeoffs_and_safe_override_choices():
    result = select_engine("risk_sizing", "BALANCED")
    assert result["override_policy"]["allowed"] is True
    assert result["override_policy"]["choices"] == [
        "DETERMINISTIC_RULE_ENGINE",
        "CONVEX_OPTIMIZATION_RESEARCH",
    ]
    assert result["override_policy"]["may_bypass_policy_or_risk_controls"] is False
    assert "quality_and_calibration_evidence" in result["selection_criteria"]
    assert result["profile_tradeoff"]["priority"] == "reliability_quality_cost"


def test_selection_never_fabricates_resource_benchmarks():
    result = select_engine("technical_screening")
    measurement = result["resource_measurement"]
    assert measurement["status"] == "NOT_MEASURED"
    assert measurement["cpu"] is None
    assert measurement["ram_mb"] is None
    assert measurement["vram_mb"] is None
    assert measurement["latency_ms"] is None


def test_repository_package_is_not_shadowed_by_an_installed_distribution():
    from pathlib import Path
    import finai_intelligence.model_selection as model_selection

    expected = Path(__file__).resolve().parents[1] / "finai_intelligence" / "model_selection.py"
    assert Path(model_selection.__file__).resolve() == expected

@pytest.mark.parametrize("task,engine", [
    ("strategy_suitability", "DETERMINISTIC_MULTI_FACTOR_RANKER"),
    ("options_risk_analysis", "DETERMINISTIC_OPTION_PRICING_AND_GREEKS"),
    ("arbitrage_screening", "DETERMINISTIC_NET_EDGE_AND_DATA_QUALITY_GATE"),
    ("backtest_validation", "CHRONOLOGICAL_VALIDATION_ENGINE"),
])
def test_trading_specialist_tasks_select_deterministic_auditable_engines(task, engine):
    result = select_engine(task)
    assert result["selected_engine"] == engine
    assert result["live_trading_enabled"] is False
    assert result["resource_measurement"]["status"] == "NOT_MEASURED"
    assert result["override_policy"]["may_bypass_policy_or_risk_controls"] is False


def test_event_context_never_fabricates_a_news_or_sentiment_feed():
    result = select_engine("event_context")
    assert result["selected_engine"] == "UNAVAILABLE_WITHOUT_CONFIGURED_EVENT_SOURCE"
    assert result["availability"] == "SOURCE_UNAVAILABLE"
    assert "No news or event feed is assumed" in result["reason"]


def test_new_trading_tasks_fail_closed_in_offline_profile():
    for task in ("strategy_suitability", "options_risk_analysis", "arbitrage_screening", "backtest_validation", "event_context"):
        result = select_engine(task, "OFFLINE", hosted_provider_available=True)
        assert result["profile"] == "OFFLINE"
        assert result["live_trading_enabled"] is False


def test_selector_distinguishes_computational_model_family_from_trading_strategy():
    from finai_intelligence.model_selection import ENGINE_FAMILIES, ENGINE_EVIDENCE_LEVEL

    risk = select_engine("risk_sizing")
    options = select_engine("options_risk_analysis")
    hosted = select_engine("multilingual_explanation", hosted_provider_available=True)

    assert risk["engine_family"] == ENGINE_FAMILIES["DETERMINISTIC_RULE_ENGINE"]
    assert risk["evidence_level"] == ENGINE_EVIDENCE_LEVEL["DETERMINISTIC_RULE_ENGINE"]
    assert options["engine_family"] == "Financial & quantitative"
    assert hosted["engine_family"] == "Language & reasoning / transformer architectures"
    for result in (risk, options, hosted):
        assert result["model_vs_strategy"]["selected_engine_is_computational_family"] is True
        assert result["model_vs_strategy"]["trading_strategy_is_separate_registry"] is True
        assert result["model_vs_strategy"]["strategy_selection_authority"] == "TRADING_INTELLIGENCE_SUITABILITY_AND_RISK_GATES"
        assert result["live_trading_enabled"] is False


def test_research_only_family_is_not_misrepresented_as_validated():
    result = select_engine("systemic_risk", "RESEARCH")
    assert result["engine_family"] == "Causal AI / graph & network"
    assert result["evidence_level"] == "RESEARCH_ONLY"
    assert result["resource_measurement"]["status"] == "NOT_MEASURED"


def test_recommended_profile_alias_matches_balanced_without_changing_safety():
    recommended = select_engine("risk_sizing", "RECOMMENDED")
    balanced = select_engine("risk_sizing", "BALANCED")
    assert recommended == balanced
    assert recommended["profile_label"] == "Recommended / Best for Me"
    assert recommended["selected_engine"] == "DETERMINISTIC_RULE_ENGINE"
    assert recommended["live_trading_enabled"] is False


def test_recommended_alias_uses_hosted_specialist_only_when_server_confirms_availability():
    unavailable = select_engine("multilingual_explanation", "RECOMMENDED")
    available = select_engine(
        "multilingual_explanation", "RECOMMENDED", hosted_provider_available=True
    )
    assert unavailable["availability"] == "DEGRADED_TEMPLATE_ONLY"
    assert unavailable["selected_engine"] == "EVIDENCE_GROUNDED_TEMPLATE"
    assert available["selected_engine"] == "HOSTED_MULTILINGUAL_LLM"
    assert available["live_trading_enabled"] is False



def test_forecasting_and_retrieval_are_canonical_task_routes():
    forecasting = select_engine("forecasting")
    retrieval = select_engine("retrieval")

    assert forecasting["selected_engine"] == "STATISTICAL_FORECAST_BASELINE"
    assert forecasting["engine_family"] == "Statistical forecasting"
    assert forecasting["evidence_level"] == "IMPLEMENTED_BASELINE_NOT_PERFORMANCE_VALIDATED"
    assert "rolling-origin" in forecasting["validation_required"].lower()

    assert retrieval["selected_engine"] == "LOCAL_EVIDENCE_RETRIEVAL"
    assert retrieval["engine_family"] == "Embedding & Retrieval"
    assert retrieval["evidence_level"] == "IMPLEMENTED_LEXICAL_BASELINE_OPTIONAL_SEMANTIC"
    assert "recall@k" in retrieval["validation_required"].lower()
