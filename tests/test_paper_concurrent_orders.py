"""Concurrency regressions for atomic paper-ledger risk reservation.

These tests exercise independent SQLite connections, not a shared Python lock.
The ledger must serialize the read-check-write transaction across callers.
"""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from paper_trading.ledger import LedgerError, PaperTradingLedger


def _race(calls):
    barrier = Barrier(len(calls))

    def run(call):
        barrier.wait(timeout=5)
        try:
            return ("FILLED", call())
        except LedgerError as exc:
            return ("REJECTED", str(exc))

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(run, calls))


def test_concurrent_buys_cannot_overdraw_shared_paper_cash(tmp_path):
    path = tmp_path / "concurrent-cash.sqlite3"
    first = PaperTradingLedger(path, 1000, max_order_notional=1000)
    second = PaperTradingLedger(path, 1000, max_order_notional=1000)

    results = _race([
        lambda: first.place_order("AAA", "BUY", 8, 100),
        lambda: second.place_order("BBB", "BUY", 8, 100),
    ])

    assert sorted(status for status, _ in results) == ["FILLED", "REJECTED"]
    assert first.portfolio()["cash_balance"] == "199.20"
    assert len(first.orders(20)) == 1
    assert sum(1 for status, _ in results if status == "REJECTED") == 1


def test_concurrent_duplicate_client_order_id_creates_one_fill(tmp_path):
    path = tmp_path / "concurrent-idempotency.sqlite3"
    first = PaperTradingLedger(path, 10000)
    second = PaperTradingLedger(path, 10000)

    results = _race([
        lambda: first.place_order("AAA", "BUY", 2, 100, client_order_id="race-order-001"),
        lambda: second.place_order("AAA", "BUY", 2, 100, client_order_id="race-order-001"),
    ])

    assert all(status == "FILLED" for status, _ in results)
    orders = first.orders(20)
    assert len(orders) == 1
    assert first.portfolio()["positions"][0]["quantity"] == "2.00000000"
    assert sorted(item[1]["idempotency_replayed"] for item in results) == [False, True]


def test_concurrent_buys_cannot_both_cross_sector_cap(tmp_path):
    path = tmp_path / "concurrent-sector.sqlite3"
    first = PaperTradingLedger(path, 10000)
    second = PaperTradingLedger(path, 10000)
    first.configure_concentration_limits(50, 100)

    results = _race([
        lambda: first.place_order("AAA", "BUY", 3, 1000, sector="Technology"),
        lambda: second.place_order("BBB", "BUY", 3, 1000, sector="Technology"),
    ])

    assert sorted(status for status, _ in results) == ["FILLED", "REJECTED"]
    assert len(first.orders(20)) == 1
    assert first.concentration_status()["current_sector_exposure_percent"] == {"TECHNOLOGY": "30.01"}

def test_concurrent_buys_cannot_both_consume_same_stop_risk_budget(tmp_path):
    path = tmp_path / "concurrent-stop-risk.sqlite3"
    first = PaperTradingLedger(path, 10000)
    second = PaperTradingLedger(path, 10000)
    first.configure_stop_risk_budget(100)

    results = _race([
        lambda: first.place_order("AAA", "BUY", 1, 100, stop_price=40),
        lambda: second.place_order("BBB", "BUY", 1, 100, stop_price=40),
    ])

    # Entry fees are included in average cost, so each position risks INR 60.10.
    assert sorted(status for status, _ in results) == ["FILLED", "REJECTED"]
    summary = first.open_position_stop_risk()
    assert summary["complete"] is True
    assert summary["total_stop_risk"] == "60.10"
    assert len(first.orders(20)) == 1

def test_concurrent_buys_cannot_both_cross_same_symbol_position_cap(tmp_path):
    path = tmp_path / "concurrent-position-cap.sqlite3"
    first = PaperTradingLedger(path, 1000, max_position_notional=500)
    second = PaperTradingLedger(path, 1000, max_position_notional=500)

    results = _race([
        lambda: first.place_order("AAA", "BUY", 3, 100),
        lambda: second.place_order("AAA", "BUY", 3, 100),
    ])

    # BEGIN IMMEDIATE serializes the projected-position read/check/write.
    # One 300-unit fill is allowed; the second would take the symbol to 600.
    assert sorted(status for status, _ in results) == ["FILLED", "REJECTED"]
    portfolio = first.portfolio()
    assert len(portfolio["positions"]) == 1
    assert portfolio["positions"][0]["symbol"] == "AAA"
    assert portfolio["positions"][0]["quantity"] == "3.00000000"
    assert len(first.orders(20)) == 1
