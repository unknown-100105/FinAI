"""Regression tests for fail-closed paper BUYs under an active stop-risk budget."""

import pytest

from paper_trading.ledger import LedgerError, PaperTradingLedger


def test_active_stop_budget_rejects_new_buy_without_a_stop_and_rolls_back(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3", starting_cash="10000")
    ledger.configure_stop_risk_budget("100")

    with pytest.raises(LedgerError, match="Protect every open position first"):
        ledger.place_order(
            symbol="NOSTOP",
            side="BUY",
            quantity="2",
            price="100",
        )

    assert ledger.orders(20) == []
    portfolio = ledger.portfolio()
    assert portfolio["positions"] == []


def test_active_stop_budget_cannot_hide_an_existing_unprotected_position(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3", starting_cash="10000")
    # A legacy/unprotected holding may predate activation of the risk budget.
    ledger.place_order(symbol="LEGACY", side="BUY", quantity="1", price="100")
    ledger.configure_stop_risk_budget("100")

    with pytest.raises(LedgerError, match="Protect every open position first"):
        ledger.place_order(
            symbol="PROTECTED",
            side="BUY",
            quantity="1",
            price="100",
            stop_price="95",
        )

    orders = ledger.orders(20)
    assert len(orders) == 1
    assert orders[0]["symbol"] == "LEGACY"
    portfolio = ledger.portfolio()
    assert [position["symbol"] for position in portfolio["positions"]] == ["LEGACY"]
