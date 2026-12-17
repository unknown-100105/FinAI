"""Regression coverage for large but supported paper stop-risk totals."""

from decimal import getcontext

from paper_trading.stop_risk import summarize_open_stop_risk


def test_large_valid_total_serializes_under_explicit_decimal_precision():
    result = summarize_open_stop_risk([
        {
            "symbol": "LARGE",
            "quantity": "1",
            "average_cost": "1000000000000000000000000000000",
            "stop_price": "1",
            "multiplier": "1",
        }
    ])

    assert result["complete"] is True
    assert result["total_stop_risk"] == "999999999999999999999999999999.00"


def test_large_total_does_not_mutate_process_decimal_context():
    original = getcontext().prec
    summarize_open_stop_risk([
        {"symbol": "LARGE", "quantity": "1", "average_cost": "1e30", "stop_price": "1", "multiplier": "1"}
    ])
    assert getcontext().prec == original
