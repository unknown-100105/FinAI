from decimal import Decimal

import pytest

from paper_trading.stop_risk import StopRiskError, summarize_open_stop_risk


def test_sums_stop_risk_with_contract_multiplier():
    result = summarize_open_stop_risk([
        {"symbol": "ABC", "quantity": "10", "average_cost": "100", "stop_price": "95", "multiplier": "1"},
        {"symbol": "FUT1", "quantity": "2", "average_cost": "200", "stop_price": "190", "multiplier": "5"},
    ])
    assert result["complete"] is True
    assert result["total_stop_risk"] == "150.00"
    assert result["open_position_count"] == 2


def test_missing_stop_makes_total_unknown_not_zero():
    result = summarize_open_stop_risk([
        {"symbol": "ABC", "quantity": "10", "average_cost": "100", "stop_price": "95", "multiplier": "1"},
        {"symbol": "XYZ", "quantity": "2", "average_cost": "20", "stop_price": None, "multiplier": None},
    ])
    assert result["complete"] is False
    assert result["total_stop_risk"] is None
    assert result["unprotected_symbols"] == ["XYZ"]


def test_flat_positions_do_not_require_stop():
    result = summarize_open_stop_risk([
        {"symbol": "ABC", "quantity": "0", "average_cost": "100", "stop_price": None, "multiplier": None}
    ])
    assert result["complete"] is True
    assert result["total_stop_risk"] == "0.00"
    assert result["open_position_count"] == 0


@pytest.mark.parametrize("stop", ["100", "101", "0", "-1"])
def test_long_stop_must_be_positive_and_below_average_cost(stop):
    with pytest.raises(StopRiskError, match="stop_price"):
        summarize_open_stop_risk([
            {"symbol": "ABC", "quantity": "1", "average_cost": "100", "stop_price": stop, "multiplier": "1"}
        ])


def test_invalid_or_non_finite_multiplier_is_rejected():
    with pytest.raises(StopRiskError, match="multiplier"):
        summarize_open_stop_risk([
            {"symbol": "ABC", "quantity": "1", "average_cost": "100", "stop_price": "90", "multiplier": "NaN"}
        ])


def test_duplicate_symbols_are_rejected_case_insensitively():
    with pytest.raises(StopRiskError, match="duplicate"):
        summarize_open_stop_risk([
            {"symbol": "abc", "quantity": "1", "average_cost": "100", "stop_price": "90", "multiplier": "1"},
            {"symbol": " ABC ", "quantity": "1", "average_cost": "100", "stop_price": "90", "multiplier": "1"},
        ])
