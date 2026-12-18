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


def test_total_matches_sum_of_cent_rounded_position_risk():
    result = summarize_open_stop_risk([
        {"symbol": "A", "quantity": "1", "average_cost": "10", "stop_price": "9.996", "multiplier": "1"},
        {"symbol": "B", "quantity": "1", "average_cost": "10", "stop_price": "9.996", "multiplier": "1"},
    ])
    assert [p["risk_amount"] for p in result["protected_positions"]] == ["0.01", "0.01"]
    assert result["total_stop_risk"] == "0.02"
    assert sum(Decimal(p["risk_amount"]) for p in result["protected_positions"]) == Decimal(result["total_stop_risk"])


def test_positive_sub_paisa_risk_never_rounds_to_zero():
    result = summarize_open_stop_risk([
        {"symbol": "DUST", "quantity": "1", "average_cost": "10", "stop_price": "9.9999", "multiplier": "1"}
    ])
    assert result["protected_positions"] == [{"symbol": "DUST", "risk_amount": "0.01"}]
    assert result["total_stop_risk"] == "0.01"


def test_rounding_up_is_applied_after_contract_multiplier():
    result = summarize_open_stop_risk([
        {"symbol": "MICRO", "quantity": "0.5", "average_cost": "10", "stop_price": "9.999", "multiplier": "2"}
    ])
    assert result["total_stop_risk"] == "0.01"


@pytest.mark.parametrize("symbol", [123, True, None, [], {}])
def test_position_symbol_must_be_text_without_coercion(symbol):
    with pytest.raises(StopRiskError, match="symbol must be text"):
        summarize_open_stop_risk([
            {"symbol": symbol, "quantity": "1", "average_cost": "100", "stop_price": "90", "multiplier": "1"}
        ])


@pytest.mark.parametrize("symbol", ["", "A/B", "A:B", "A\u202eB", "A\nB", "A" * 25])
def test_position_symbol_rejects_unsupported_or_invisible_characters(symbol):
    with pytest.raises(StopRiskError, match="symbol"):
        summarize_open_stop_risk([
            {"symbol": symbol, "quantity": "1", "average_cost": "100", "stop_price": "90", "multiplier": "1"}
        ])


def test_canonically_equivalent_symbols_are_duplicate_identity():
    composed = "CAFÉ"
    decomposed = "CAFE\u0301"
    with pytest.raises(StopRiskError, match="duplicate"):
        summarize_open_stop_risk([
            {"symbol": composed, "quantity": "1", "average_cost": "100", "stop_price": "90", "multiplier": "1"},
            {"symbol": decomposed, "quantity": "1", "average_cost": "100", "stop_price": "90", "multiplier": "1"},
        ])

@pytest.mark.parametrize("value", [True, False, None])
def test_boolean_and_null_financial_values_are_not_coerced(value):
    with pytest.raises(StopRiskError, match="valid decimal"):
        summarize_open_stop_risk([
            {"symbol": "ABC", "quantity": value, "average_cost": "100", "stop_price": "90", "multiplier": "1"}
        ])


@pytest.mark.parametrize("value", ["1e9999", "9" * 65, "1." + ("2" * 41)])
def test_extreme_decimal_representation_is_rejected_before_arithmetic(value):
    with pytest.raises(StopRiskError):
        summarize_open_stop_risk([
            {"symbol": "ABC", "quantity": value, "average_cost": "100", "stop_price": "90", "multiplier": "1"}
        ])


def test_large_but_bounded_values_use_private_decimal_precision():
    result = summarize_open_stop_risk([
        {"symbol": "BIG", "quantity": "1000000000000", "average_cost": "1000000000000",
         "stop_price": "999999999999", "multiplier": "1000000"}
    ])
    assert result["total_stop_risk"] == "1000000000000000000.00"
