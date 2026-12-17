"""Position-lifecycle regressions for persisted paper stop-risk metadata."""

from paper_trading.ledger import PaperTradingLedger


def test_partial_and_full_sell_recompute_stop_risk_and_clear_closed_stop(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "position-lifecycle.sqlite3")
    ledger.configure_stop_risk_budget("100")

    ledger.place_order("ABC", "BUY", 10, 100, stop_price=95)
    opened = ledger.stop_risk_budget_status()
    assert opened["complete"] is True
    assert opened["current_open_stop_risk"] == "51.00"

    # A partial reduction must retain the stop while reducing the risk base.
    ledger.place_order("ABC", "SELL", 4, 110)
    partial = ledger.stop_risk_budget_status()
    assert partial["complete"] is True
    assert partial["current_open_stop_risk"] == "30.60"
    assert ledger.open_position_stop_risk()["open_position_count"] == 1

    # Closing the position must remove lifecycle-bound stop metadata. A later
    # re-entry cannot inherit a stale stop from the previous position.
    ledger.place_order("ABC", "SELL", 6, 110)
    closed = ledger.stop_risk_budget_status()
    assert closed["complete"] is True
    assert closed["current_open_stop_risk"] == "0.00"
    assert ledger.open_position_stop_risk()["open_position_count"] == 0

    # Re-entry with a new cost basis must require and accept a fresh stop.
    ledger.place_order("ABC", "BUY", 1, 200, stop_price=190)
    reentered = ledger.stop_risk_budget_status()
    assert reentered["complete"] is True
    assert reentered["current_open_stop_risk"] == "10.21"
