"""Atomic rollback contract for paper stop-risk budget rejection."""
import sqlite3

import pytest

from paper_trading.ledger import LedgerError, PaperTradingLedger


def test_over_budget_buy_rolls_back_cash_position_stop_and_order(tmp_path):
    db_path = tmp_path / "atomic-stop-risk.sqlite3"
    ledger = PaperTradingLedger(db_path)
    ledger.configure_stop_risk_budget("50")

    with pytest.raises(LedgerError, match="exceeds configured budget"):
        ledger.place_order("ABC", "BUY", 10, 100, stop_price=95, client_order_id="over-budget")

    # The order path writes account/position/stop rows before evaluating the
    # aggregate snapshot. The BEGIN IMMEDIATE transaction must roll all of
    # those writes back when the projected risk is rejected.
    with sqlite3.connect(db_path) as con:
        cash = con.execute(
            "SELECT cash_balance FROM paper_account WHERE account_id=1"
        ).fetchone()[0]
        positions = con.execute("SELECT COUNT(*) FROM paper_positions").fetchone()[0]
        stops = con.execute("SELECT COUNT(*) FROM paper_position_stops").fetchone()[0]
        orders = con.execute("SELECT COUNT(*) FROM paper_orders").fetchone()[0]
        idempotency = con.execute(
            "SELECT COUNT(*) FROM paper_orders WHERE client_order_id='over-budget'"
        ).fetchone()[0]

    assert cash == "1000000.00"
    assert positions == 0
    assert stops == 0
    assert orders == 0
    assert idempotency == 0
    assert ledger.stop_risk_budget_status()["current_open_stop_risk"] == "0.00"
