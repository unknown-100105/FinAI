"""Regression tests for bounded paper-ledger Decimal quantization."""
import pytest

from paper_trading.ledger import LedgerError, PaperTradingLedger


def test_oversized_order_is_rejected_by_notional_guard_not_decimal_context(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "large-order.sqlite3", 1000)

    # Both values are within the ledger parser's supported magnitude, but
    # their product needs more than Decimal's default precision to quantize.
    with pytest.raises(LedgerError, match="exceeds configured per-order limit"):
        ledger.place_order("LARGE", "BUY", "10000000000000000000000000", "100000000000000000000")


def test_large_bounded_starting_cash_quantizes_without_global_context_change(tmp_path):
    from decimal import getcontext

    before = getcontext().prec
    ledger = PaperTradingLedger(tmp_path / "large-cash.sqlite3", "1000000000000000000000000000000")
    assert ledger.portfolio()["cash_balance"] == "1000000000000000000000000000000.00"
    assert getcontext().prec == before
