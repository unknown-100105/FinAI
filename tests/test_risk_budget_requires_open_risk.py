import pytest

from trading_intelligence.risk_budget import allocate_portfolio_risk


def _payload():
    return {
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "TEST",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 25,
            "estimated_cost_bps": 5,
            "confidence": 0.8,
        }],
    }


def test_missing_open_risk_fails_closed_in_domain_allocator():
    payload = _payload()
    del payload["open_risk_amount"]

    with pytest.raises(ValueError, match="open_risk_amount is required"):
        allocate_portfolio_risk(payload)


def test_explicit_zero_open_risk_remains_valid():
    result = allocate_portfolio_risk(_payload())

    assert result["existing_open_risk"] == 0
    assert result["allocations"][0]["decision"] == "PAPER_SIZING_CANDIDATE"


@pytest.mark.parametrize("value", [-0.01, float("nan"), float("inf")])
def test_invalid_open_risk_never_falls_back_to_zero(value):
    payload = _payload()
    payload["open_risk_amount"] = value

    with pytest.raises(ValueError):
        allocate_portfolio_risk(payload)
