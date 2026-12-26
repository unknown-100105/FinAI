"""Explicit option strategy registry contracts for suitability ranking."""
import pytest

from trading_intelligence.catalog import build_catalog
from trading_intelligence.strategy_suitability import (
    OPTIONS_STRATEGY_STYLES,
    rank_strategy_candidates,
)


def _context(**overrides):
    value = {
        "asset_class": "options",
        "regime": "volatile",
        "data_status": "VALID",
        "observed_age_seconds": 5,
        "max_data_age_seconds": 60,
        "contract_metadata_valid": True,
    }
    value.update(overrides)
    return value


def _candidate(style, **overrides):
    value = {
        "style": style,
        "expected_edge_bps": 40,
        "estimated_cost_bps": 5,
        "confidence": 0.85,
        "liquidity_score": 0.9,
        "risk_approved": True,
        "option_legs_valid": True,
        **({"underlying_coverage_valid": True} if style in {"short_call", "covered_call", "protective_put", "collar"} else {}),
        **({"cash_secured_valid": True} if style in {"short_put", "cash_secured_put"} else {}),
    }
    value.update(overrides)
    return value


@pytest.mark.parametrize("style", sorted(OPTIONS_STRATEGY_STYLES))
def test_registered_option_strategies_can_be_ranked_for_review(style):
    result = rank_strategy_candidates(_context(), [_candidate(style)])
    assert result["decision"] == "CANDIDATE_FOR_REVIEW"
    assert result["ranked_candidates"][0]["style"] == style
    assert result["ranked_candidates"][0]["status"] == "SUITABLE_FOR_REVIEW"
    assert result["ranked_candidates"][0]["reasons"] == []


@pytest.mark.parametrize("style", sorted(OPTIONS_STRATEGY_STYLES))
def test_option_strategies_fail_closed_without_verified_leg_metadata(style):
    result = rank_strategy_candidates(
        _context(), [_candidate(style, option_legs_valid=False)]
    )
    assert result["decision"] == "NO_TRADE"
    assert "OPTIONS_LEG_METADATA_UNVERIFIED" in result["ranked_candidates"][0]["reasons"]


@pytest.mark.parametrize("style", sorted(OPTIONS_STRATEGY_STYLES))
def test_option_strategies_cannot_be_ranked_in_cash_equity_context(style):
    result = rank_strategy_candidates(
        _context(asset_class="equity"), [_candidate(style)]
    )
    assert result["decision"] == "NO_TRADE"
    assert "OPTIONS_STRATEGY_REQUIRES_OPTIONS_ASSET" in result["ranked_candidates"][0]["reasons"]


def test_option_strategy_registry_is_distinct_from_ai_model_taxonomy():
    # This registry enumerates trading structures; it does not imply a model,
    # payoff engine, exchange margin rule or live contract feed is available.
    assert "iron_condor" in OPTIONS_STRATEGY_STYLES
    assert "GARCH" not in OPTIONS_STRATEGY_STYLES



@pytest.mark.parametrize(
    "strategy_id,expected_warning",
    [
        ("long_strangle", "Maximum theoretical loss is premium paid"),
        ("short_strangle", "theoretically unlimited on the call side"),
    ],
)
def test_strangle_catalog_distinguishes_long_and_short_tail_risk(strategy_id, expected_warning):
    strategies = {item["id"]: item for item in build_catalog()["strategies"]}
    assert strategy_id in strategies
    entry = strategies[strategy_id]
    assert entry["status"] == "implemented_limited"
    assert "OPTIONS" in entry["asset_classes"]
    assert expected_warning in entry["risk_disclosure"]
    assert "verified contract multipliers" in entry["prerequisites"] or strategy_id == "long_strangle"
