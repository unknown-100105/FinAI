from decimal import Decimal
import pytest
from paper_trading.ledger import LedgerError, PaperTradingLedger


def test_buy_updates_cash_average_cost_and_portfolio(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3")
    order = ledger.place_order("abc", "BUY", 2, 100)
    portfolio = ledger.portfolio()
    assert order["status"] == "FILLED_SIMULATED"
    assert portfolio["cash_balance"] == "999799.80"
    assert portfolio["total_market_value"] == "200.00"
    assert portfolio["positions"][0]["average_cost"] == "100.10000000"
    assert portfolio["total_unrealized_pl"] == "-0.20"


def test_sell_partial_tracks_realized_profit_and_remaining_position(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3")
    ledger.place_order("ABC", "BUY", 2, 100)
    sell = ledger.place_order("ABC", "SELL", 1, 120)
    portfolio = ledger.portfolio()
    assert sell["realized_pl"] == "19.78"
    assert portfolio["cash_balance"] == "999919.68"
    assert portfolio["positions"][0]["quantity"] == "1.00000000"
    assert portfolio["positions"][0]["last_simulated_price"] == "120.00"
    assert portfolio["positions"][0]["unrealized_pl"] == "19.90"


def test_rejects_oversell_and_insufficient_cash_without_mutating(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3", starting_cash=100)
    with pytest.raises(LedgerError, match="Insufficient simulated cash"):
        ledger.place_order("ABC", "BUY", 2, 100)
    ledger.place_order("ABC", "BUY", 1, 20)
    with pytest.raises(LedgerError, match="Insufficient simulated holdings"):
        ledger.place_order("ABC", "SELL", 2, 30)
    assert ledger.portfolio()["cash_balance"] == "79.98"
    assert len(ledger.orders()) == 1


def test_persistence_and_order_history(tmp_path):
    path = tmp_path / "paper.sqlite3"
    ledger = PaperTradingLedger(path)
    ledger.place_order("ABC", "BUY", 1, 50)
    reopened = PaperTradingLedger(path)
    assert reopened.portfolio()["positions"][0]["symbol"] == "ABC"
    assert reopened.orders()[0]["side"] == "BUY"


def test_reset_returns_cash_and_clears_simulated_history(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3", starting_cash=25000)
    ledger.place_order("ABC", "BUY", 10, 100)
    result = ledger.reset()
    assert result["cash_balance"] == "25000.00"
    assert ledger.portfolio()["positions"] == []
    assert ledger.orders() == []


def test_validation_and_decimal_precision(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3")
    with pytest.raises(LedgerError):
        ledger.place_order("BAD SYMBOL", "BUY", 1, 100)
    with pytest.raises(LedgerError):
        ledger.place_order("ABC", "BUY", 0, 100)
    with pytest.raises(LedgerError):
        ledger.place_order("ABC", "BUY", 1, 100, fee_rate=Decimal("0.05"))
