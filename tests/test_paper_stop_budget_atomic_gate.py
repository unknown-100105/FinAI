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



def test_risk_reducing_sell_repairs_legacy_gap_and_reenables_protected_buys(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3", starting_cash="10000")
    ledger.place_order(symbol="LEGACY", side="BUY", quantity="1", price="100")
    ledger.configure_stop_risk_budget("100")

    # The budget blocks adding exposure while any open holding is unprotected.
    with pytest.raises(LedgerError, match="Protect every open position first"):
        ledger.place_order(
            symbol="NEW",
            side="BUY",
            quantity="1",
            price="100",
            stop_price="95",
        )

    # A risk-reducing close must remain possible so the user can repair a
    # legacy account instead of being trapped by the fail-closed BUY gate.
    sell = ledger.place_order(
        symbol="LEGACY",
        side="SELL",
        quantity="1",
        price="100",
    )
    assert sell["side"] == "SELL"
    assert ledger.portfolio()["positions"] == []

    # Once the unknown-risk legacy position is closed, a protected BUY can
    # proceed and the active aggregate stop budget remains enforced.
    buy = ledger.place_order(
        symbol="NEW",
        side="BUY",
        quantity="1",
        price="100",
        stop_price="95",
    )
    assert buy["side"] == "BUY"
    assert [p["symbol"] for p in ledger.portfolio()["positions"]] == ["NEW"]
    summary = ledger.open_position_stop_risk()
    assert summary["complete"] is True
    assert summary["total_stop_risk"] is not None


def test_stop_budget_overrun_rolls_back_entire_buy_and_allows_within_budget_retry(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3", starting_cash="10000")
    ledger.configure_stop_risk_budget("4")
    before_cash = ledger.portfolio()["cash_balance"]

    # The proposed fill is valid and protected, but its stop loss exceeds the
    # aggregate account budget. The entire transaction must be rolled back.
    with pytest.raises(LedgerError, match="exceeds configured budget"):
        ledger.place_order(
            symbol="OVERBUDGET",
            side="BUY",
            quantity="1",
            price="100",
            stop_price="95",
        )

    assert ledger.orders(20) == []
    assert ledger.portfolio()["positions"] == []
    assert ledger.portfolio()["cash_balance"] == before_cash

    # A smaller stop distance fits the same budget and may be committed.
    accepted = ledger.place_order(
        symbol="WITHINBUDGET",
        side="BUY",
        quantity="1",
        price="100",
        stop_price="97",
    )
    assert accepted["side"] == "BUY"
    summary = ledger.open_position_stop_risk()
    assert summary["complete"] is True
    assert float(summary["total_stop_risk"]) <= 4


def test_existing_and_proposed_positions_share_one_atomic_stop_budget(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "aggregate.sqlite3", starting_cash="10000")
    ledger.configure_stop_risk_budget("7")
    first = ledger.place_order(
        symbol="FIRST", side="BUY", quantity="1", price="100", stop_price="95"
    )
    assert first["status"] == "FILLED_SIMULATED"
    before = ledger.portfolio()
    before_orders = ledger.orders(20)

    # The ledger capitalizes simulated entry fees into average cost: the first
    # position therefore carries INR 5.10 stop risk and the proposed one INR 3.10.
    # The post-fill total (INR 8.20) must be rejected in the same transaction.
    with pytest.raises(LedgerError, match="Projected open stop-risk 8.20 INR"):
        ledger.place_order(
            symbol="SECOND", side="BUY", quantity="1", price="100", stop_price="97"
        )

    assert ledger.portfolio() == before
    assert ledger.orders(20) == before_orders
    assert ledger.open_position_stop_risk()["total_stop_risk"] == "5.10"


def test_widening_a_persisted_stop_cannot_commit_over_active_budget(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "stop-update.sqlite3", starting_cash="10000")
    ledger.place_order(
        symbol="ABC", side="BUY", quantity="1", price="100", stop_price="98"
    )
    ledger.configure_stop_risk_budget("3")
    before = ledger.open_position_stop_risk()

    # Widening the loss distance from INR 2 to INR 4 would breach the budget.
    with pytest.raises(LedgerError, match="exceeds configured budget"):
        ledger.set_position_stop("ABC", "96")

    after = ledger.open_position_stop_risk()
    assert after == before
    # Simulated BUY fees are capitalized into average cost (100.10), so
    # the persisted stop-risk estimate is INR 2.10, not INR 2.00.
    assert after["total_stop_risk"] == "2.10"
