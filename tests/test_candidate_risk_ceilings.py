"""Regression coverage for candidate-level risk ceilings.

These limits are reductions of the portfolio-wide allowance, never overrides.
"""
import pytest

from trading_intelligence.risk_budget import allocate_portfolio_risk


def _base(candidates):
    return {
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 20,
        "max_new_notional_percent": 100,
        "candidates": candidates,
    }


def test_candidate_risk_ceiling_reduces_shared_budget_without_exceeding_it():
    result = allocate_portfolio_risk(_base([{
        "symbol": "CAP", "entry_price": 100, "stop_price": 90,
        "expected_edge_bps": 100, "max_risk_percent": 0.25,
    }]))
    item = result["allocations"][0]
    assert item["effective_max_risk_percent"] == pytest.approx(0.25)
    assert item["risk_amount"] <= 250
    assert result["new_risk_allocated"] <= 250


def test_candidate_position_ceiling_cannot_loosen_portfolio_ceiling():
    result = allocate_portfolio_risk(_base([{
        "symbol": "CAP", "entry_price": 100, "stop_price": 99,
        "expected_edge_bps": 100, "max_position_percent": 80,
    }]))
    item = result["allocations"][0]
    assert item["effective_max_position_percent"] == pytest.approx(20)
    assert item["notional"] <= 20_000


def test_stricter_candidate_position_ceiling_is_applied():
    result = allocate_portfolio_risk(_base([{
        "symbol": "CAP", "entry_price": 100, "stop_price": 99,
        "expected_edge_bps": 100, "max_position_percent": 0.5,
    }]))
    item = result["allocations"][0]
    assert item["effective_max_position_percent"] == pytest.approx(0.5)
    assert item["notional"] <= 500


@pytest.mark.parametrize("value", [0, -0.1, 10.01, float("nan"), float("inf")])
def test_invalid_candidate_risk_ceiling_is_rejected(value):
    with pytest.raises(ValueError, match="max_risk_percent"):
        allocate_portfolio_risk(_base([{
            "symbol": "BAD", "entry_price": 100, "stop_price": 90,
            "expected_edge_bps": 100, "max_risk_percent": value,
        }]))
