from decimal import Decimal
import pytest
from paper_trading.ledger import LedgerError, PaperTradingLedger, IdempotencyConflictError




def test_idempotency_replays_same_order_and_rejects_changed_payload(tmp_path):
    path = tmp_path / "idempotency.sqlite3"
    ledger = PaperTradingLedger(path, starting_cash=1000)
    first = ledger.place_order("abc", "BUY", 2, 10, client_order_id="retry-001")
    portfolio_after_first = ledger.portfolio()
    duplicate = ledger.place_order("ABC", "BUY", 2, 10, client_order_id="retry-001")
    assert duplicate["idempotency_replayed"] is True
    assert duplicate["order_id"] == first["order_id"]
    assert duplicate["cash_balance"] == first["cash_balance"]
    assert ledger.portfolio() == portfolio_after_first
    assert len(ledger.orders()) == 1
    reopened = PaperTradingLedger(path)
    assert reopened.place_order("ABC", "BUY", 2, 10, client_order_id="retry-001")["idempotency_replayed"] is True
    with pytest.raises(IdempotencyConflictError, match="different order parameters"):
        reopened.place_order("ABC", "BUY", 3, 10, client_order_id="retry-001")
    assert len(reopened.orders()) == 1


def test_client_order_id_validation(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "bad-id.sqlite3")
    with pytest.raises(LedgerError, match="Client order id"):
        ledger.place_order("ABC", "BUY", 1, 10, client_order_id="invalid id")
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


def test_statistics_summarize_full_history_and_sell_win_rate(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "statistics.sqlite3", starting_cash=1000)
    ledger.place_order("ABC", "BUY", 10, 10, fee_rate=Decimal("0.001"))
    ledger.place_order("ABC", "BUY", 5, 12, fee_rate=Decimal("0.002"))
    ledger.place_order("ABC", "SELL", 4, 15, fee_rate=Decimal("0.001"))
    ledger.place_order("ABC", "SELL", 2, 9, fee_rate=Decimal("0.001"))

    stats = ledger.statistics()
    assert stats["order_count"] == 4
    assert stats["buy_count"] == 2
    assert stats["sell_count"] == 2
    assert stats["winning_sells"] == 1
    assert stats["losing_sells"] == 1
    assert stats["breakeven_sells"] == 0
    assert stats["win_rate_percent"] == "50.00"
    assert stats["total_fees"] == "0.30"
    assert stats["gross_buy_value"] == "160.00"
    assert stats["gross_sell_value"] == "78.00"
    assert stats["gross_turnover"] == "238.00"
    assert stats["total_realized_pl"] == "13.83"
    assert stats["gross_profit"] == "17.21"
    assert stats["gross_loss"] == "-3.38"
    assert stats["profit_factor"] == "5.09"
    assert stats["cash_balance"] == "917.70"
    assert stats["equity"] == "998.70"
    assert stats["total_return"] == "-1.30"
    assert stats["total_return_percent"] == "-0.13"
    assert stats["per_symbol"][0]["symbol"] == "ABC"
    assert stats["per_symbol"][0]["quantity_bought"] == "15.00000000"
    assert stats["per_symbol"][0]["quantity_sold"] == "6.00000000"
    assert stats["per_symbol"][0]["open_quantity"] == "9.00000000"


def test_statistics_empty_account_has_safe_zero_denominators(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "empty-statistics.sqlite3", starting_cash=25000)
    stats = ledger.statistics()
    assert stats["order_count"] == 0
    assert stats["sell_count"] == 0
    assert stats["win_rate_percent"] == "0.00"
    assert stats["profit_factor"] is None
    assert stats["gross_turnover"] == "0.00"
    assert stats["total_return"] == "0.00"
    assert stats["total_return_percent"] == "0.00"
    assert stats["per_symbol"] == []


def test_statistics_count_all_orders_not_recent_order_page(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "long-statistics.sqlite3", starting_cash=1000)
    for _ in range(205):
        ledger.place_order("ABC", "BUY", 1, 1)
    stats = ledger.statistics()
    assert stats["order_count"] == 205
    assert stats["buy_count"] == 205
    assert stats["gross_buy_value"] == "205.00"
    assert stats["per_symbol"][0]["order_count"] == 205
    assert stats["per_symbol"][0]["open_quantity"] == "205.00000000"
