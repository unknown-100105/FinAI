"""Regression for quantity-step precision versus serialized allocator units."""
import pytest

from trading_intelligence.risk_budget import allocate_portfolio_risk


def _payload(quantity_step):
    return {
        "account_equity": 10000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_position_percent": 20,
        "candidates": [{
            "symbol": "LOT",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
            "confidence": 0.8,
            "quantity_step": quantity_step,
        }],
    }


def test_allocator_rejects_quantity_step_finer_than_serialized_units():
    with pytest.raises(ValueError, match="precision must not exceed 8 decimal places"):
        allocate_portfolio_risk(_payload(0.000000001))


def test_allocator_accepts_eight_decimal_quantity_step():
    result = allocate_portfolio_risk(_payload(0.00000001))
    allocation = result["allocations"][0]
    assert allocation["decision"] == "PAPER_SIZING_CANDIDATE"
    scaled = allocation["units"] / 0.00000001
    assert scaled == pytest.approx(round(scaled), abs=1e-5)
