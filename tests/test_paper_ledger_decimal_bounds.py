from decimal import Decimal

import pytest

from paper_trading.ledger import LedgerError, PaperTradingLedger


@pytest.mark.parametrize("value", [True, None])
def test_ledger_rejects_boolean_and_null_financial_inputs(tmp_path, value):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3")
    with pytest.raises(LedgerError, match="valid number"):
        ledger.place_order("ABC", "BUY", value, 100)


@pytest.mark.parametrize(
    "value",
    [
        "1" * 65,
        "1e31",
        "1e-41",
        "1e999999",
        "1e-999999",
        Decimal("1." + "1" * 41),
    ],
)
def test_ledger_rejects_unbounded_decimal_representations_before_arithmetic(tmp_path, value):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3")
    with pytest.raises(LedgerError, match="supported numeric"):
        ledger.place_order("ABC", "BUY", 1, value)


def test_ledger_accepts_normal_bounded_decimal_inputs(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3")
    result = ledger.place_order("ABC", "BUY", "0.125", "80.00")
    assert result["quantity"] == "0.12500000"
    assert result["price"] == "80.00"
