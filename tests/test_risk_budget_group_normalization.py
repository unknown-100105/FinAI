"""Regression tests for exposure-group normalization safety."""

import pytest

from trading_intelligence.risk_budget import allocate_portfolio_risk


def _payload(existing):
    return {
        "account_equity": 100_000,
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "max_group_exposure_percent": 20,
        "existing_group_exposure_amounts": existing,
        "candidates": [{
            "symbol": "ABC",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
            "exposure_group": "TECH",
        }],
    }


def test_group_balance_keys_are_case_and_whitespace_normalized():
    result = allocate_portfolio_risk(_payload({" tech ": 19_000}))
    allocation = result["allocations"][0]
    assert allocation["exposure_group"] == "TECH"
    assert allocation["notional"] <= 1_000


def test_group_balance_normalization_collision_fails_closed():
    # Silently overwriting either value could understate existing concentration.
    with pytest.raises(ValueError, match="duplicate group keys after normalization"):
        allocate_portfolio_risk(_payload({"Tech": 5_000, " tech ": 15_000}))


@pytest.mark.parametrize("existing", [{"   ": 0}, {"TECH": -1}, {"TECH": float("nan")}])
def test_invalid_normalized_group_balance_is_rejected(existing):
    with pytest.raises(ValueError):
        allocate_portfolio_risk(_payload(existing))
