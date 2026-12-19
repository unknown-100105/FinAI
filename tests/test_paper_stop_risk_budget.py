from decimal import Decimal

import pytest

from paper_trading.ledger import IdempotencyConflictError, LedgerError, PaperTradingLedger


def make_ledger(tmp_path):
    return PaperTradingLedger(tmp_path / "risk-budget.sqlite3")


def test_stop_risk_budget_requires_protected_new_buy_and_accepts_atomic_stop(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("100")
    with pytest.raises(LedgerError, match="risk is unknown"):
        ledger.place_order("ABC", "BUY", 10, 100)
    assert ledger.portfolio()["positions"] == []

    order = ledger.place_order("ABC", "BUY", 10, 100, stop_price=95)
    assert order["status"] == "FILLED_SIMULATED"
    summary = ledger.open_position_stop_risk()
    assert summary["complete"] is True
    assert summary["total_stop_risk"] == "51.00"
    status = ledger.stop_risk_budget_status()
    assert status["enabled"] is True
    assert status["within_budget"] is True


def test_stop_risk_budget_rejects_over_budget_buy_and_rolls_back_everything(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("50")
    with pytest.raises(LedgerError, match="exceeds configured budget"):
        ledger.place_order("ABC", "BUY", 10, 100, stop_price=95)
    assert ledger.portfolio()["positions"] == []
    assert ledger.open_position_stop_risk()["open_position_count"] == 0
    assert ledger.stop_risk_budget_status()["current_open_stop_risk"] == "0.00"


def test_stop_risk_budget_rejects_buy_when_an_existing_position_is_unprotected(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.place_order("UNPROTECTED", "BUY", 1, 100)
    ledger.configure_stop_risk_budget("1000")
    with pytest.raises(LedgerError, match="Protect every open position"):
        ledger.place_order("NEW", "BUY", 1, 100, stop_price=90)
    assert {p["symbol"] for p in ledger.portfolio()["positions"]} == {"UNPROTECTED"}


def test_stop_risk_budget_uses_persisted_multiplier_and_rejects_overrun(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("255")
    ledger.place_order("FUT", "BUY", 1, 100, stop_price=95)
    ledger.set_position_multiplier("FUT", 50)
    with pytest.raises(LedgerError, match="exceeds configured budget"):
        ledger.place_order("FUT", "BUY", 1, 100)
    assert ledger.portfolio()["positions"][0]["quantity"] == "1.00000000"


def test_stop_price_is_part_of_idempotency_fingerprint(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("1000")
    ledger.place_order("ABC", "BUY", 1, 100, stop_price=90, client_order_id="buy-1")
    with pytest.raises(IdempotencyConflictError):
        ledger.place_order("ABC", "BUY", 1, 100, stop_price=91, client_order_id="buy-1")


def test_stop_risk_budget_zero_disables_enforcement(tmp_path):
    ledger = make_ledger(tmp_path)
    status = ledger.configure_stop_risk_budget("0")
    assert status["enabled"] is False
    ledger.place_order("ABC", "BUY", 1, 100)
    assert ledger.portfolio()["positions"][0]["symbol"] == "ABC"


def test_concurrent_buys_cannot_spend_the_same_remaining_risk_budget(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("51")

    def submit(order_id):
        try:
            return ledger.place_order(
                "ABC", "BUY", 10, 100, stop_price=95,
                client_order_id=order_id,
            )
        except LedgerError as exc:
            return exc

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, ("parallel-a", "parallel-b")))

    accepted = [item for item in results if isinstance(item, dict)]
    rejected = [item for item in results if isinstance(item, LedgerError)]
    assert len(accepted) == 1
    assert len(rejected) == 1
    portfolio = ledger.portfolio()
    assert len(portfolio["positions"]) == 1
    assert portfolio["positions"][0]["quantity"] == "10.00000000"
    assert ledger.open_position_stop_risk()["total_stop_risk"] == "51.00"


def test_widening_protective_stop_cannot_exceed_active_budget(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("51")
    ledger.place_order("ABC", "BUY", 10, 100, stop_price=95)

    # Moving the stop farther from entry increases modeled loss from 51 to 81.
    with pytest.raises(LedgerError, match="exceeds configured budget"):
        ledger.set_position_stop("ABC", 92)

    assert ledger.open_position_stop_risk()["total_stop_risk"] == "51.00"


def test_active_budget_prevents_clearing_a_protective_stop(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("100")
    ledger.place_order("ABC", "BUY", 10, 100, stop_price=95)

    with pytest.raises(LedgerError, match="disable the budget explicitly"):
        ledger.set_position_stop("ABC", None)

    summary = ledger.open_position_stop_risk()
    assert summary["complete"] is True
    assert summary["total_stop_risk"] == "51.00"


def test_tightening_protective_stop_is_allowed_within_budget(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("51")
    ledger.place_order("ABC", "BUY", 10, 100, stop_price=95)

    result = ledger.set_position_stop("ABC", 98)

    assert result["status"] == "PROTECTED"
    assert result["stop_price"] == "98.00"
    assert ledger.open_position_stop_risk()["total_stop_risk"] == "21.00"


def test_multiple_legacy_positions_can_be_protected_incrementally(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.place_order("AAA", "BUY", 1, 100)
    ledger.place_order("BBB", "BUY", 1, 100)
    ledger.configure_stop_risk_budget("30")

    first = ledger.set_position_stop("AAA", 90)
    assert first["status"] == "PROTECTED"
    assert ledger.open_position_stop_risk()["complete"] is False

    second = ledger.set_position_stop("BBB", 90)
    assert second["status"] == "PROTECTED"
    summary = ledger.open_position_stop_risk()
    assert summary["complete"] is True
    assert summary["total_stop_risk"] == "20.20"


def test_incomplete_portfolio_allows_tightening_but_not_widening_known_stop(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.place_order("AAA", "BUY", 1, 100)
    ledger.place_order("BBB", "BUY", 1, 100)
    ledger.configure_stop_risk_budget("100")
    ledger.set_position_stop("AAA", 90)

    with pytest.raises(LedgerError, match="unknown stop risk"):
        ledger.set_position_stop("AAA", 85)

    tightened = ledger.set_position_stop("AAA", 95)
    assert tightened["stop_price"] == "95.00"

def test_multiplier_increase_cannot_bypass_active_stop_risk_budget(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("505")
    ledger.place_order("FUT", "BUY", 2, 100, stop_price=90)

    updated = ledger.set_position_multiplier("FUT", 25)
    assert updated["multiplier"] == "25"
    assert ledger.open_position_stop_risk()["total_stop_risk"] == "505.00"

    with pytest.raises(LedgerError, match="exceeds configured budget"):
        ledger.set_position_multiplier("FUT", 26)

    assert ledger.open_position_stop_risk()["total_stop_risk"] == "505.00"


def test_multiplier_reduction_requires_explicit_budget_disable(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("505")
    ledger.place_order("FUT", "BUY", 2, 100, stop_price=90)
    ledger.set_position_multiplier("FUT", 25)

    # A lower user-entered multiplier must not make the same open exposure
    # appear safer while the aggregate risk budget is active.
    with pytest.raises(LedgerError, match="disable the budget explicitly"):
        ledger.set_position_multiplier("FUT", 20)
    assert ledger.open_position_stop_risk()["total_stop_risk"] == "505.00"

    ledger.configure_stop_risk_budget("0")
    reduced = ledger.set_position_multiplier("FUT", 20)
    assert reduced["multiplier"] == "20"
    assert ledger.open_position_stop_risk()["total_stop_risk"] == "404.00"


def test_multiplier_cannot_increase_when_any_open_stop_risk_is_unknown(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.place_order("FUT", "BUY", 1, 100, stop_price=90)
    ledger.place_order("UNPROTECTED", "BUY", 1, 100)
    ledger.configure_stop_risk_budget("1000")

    with pytest.raises(LedgerError, match="unknown stop risk"):
        ledger.set_position_multiplier("FUT", 2)

    assert ledger.open_position_stop_risk()["complete"] is False
    assert ledger.open_position_stop_risk()["protected_positions"][0]["symbol"] == "FUT"


def test_concurrent_buys_on_distinct_symbols_share_one_atomic_stop_risk_budget(tmp_path):
    """Different symbols must not each spend the same remaining portfolio risk."""
    from concurrent.futures import ThreadPoolExecutor

    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("51")

    def submit(symbol):
        try:
            return ledger.place_order(
                symbol, "BUY", 10, 100, stop_price=95,
                client_order_id=f"portfolio-risk-{symbol.lower()}",
            )
        except LedgerError as exc:
            return exc

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, ("AAA", "BBB")))

    accepted = [item for item in results if isinstance(item, dict)]
    rejected = [item for item in results if isinstance(item, LedgerError)]
    assert len(accepted) == 1
    assert len(rejected) == 1
    portfolio = ledger.portfolio()
    assert len(portfolio["positions"]) == 1
    assert portfolio["positions"][0]["quantity"] == "10.00000000"
    summary = ledger.open_position_stop_risk()
    assert summary["complete"] is True
    assert summary["total_stop_risk"] == "51.00"
    assert ledger.stop_risk_budget_status()["within_budget"] is True


def test_budget_status_uses_single_ledger_snapshot_not_nested_risk_read(tmp_path, monkeypatch):
    ledger = make_ledger(tmp_path)
    ledger.configure_stop_risk_budget("100")
    ledger.place_order("ABC", "BUY", 1, 100, stop_price=90)

    def forbidden_second_snapshot():
        raise AssertionError("status must not open a second stop-risk snapshot")

    monkeypatch.setattr(ledger, "open_position_stop_risk", forbidden_second_snapshot)
    status = ledger.stop_risk_budget_status()

    assert status["enabled"] is True
    assert status["complete"] is True
    assert status["current_open_stop_risk"] == "10.10"
    assert status["within_budget"] is True


def test_budget_status_reports_unknown_risk_without_substituting_zero(tmp_path):
    ledger = make_ledger(tmp_path)
    ledger.place_order("LEGACY", "BUY", 1, 100)
    ledger.configure_stop_risk_budget("100")

    status = ledger.stop_risk_budget_status()

    assert status["complete"] is False
    assert status["current_open_stop_risk"] is None
    assert status["within_budget"] is False
