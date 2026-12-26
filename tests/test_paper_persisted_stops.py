from decimal import Decimal

import pytest

from paper_trading.ledger import LedgerError, PaperTradingLedger


def _ledger(tmp_path):
    return PaperTradingLedger(tmp_path / "paper.sqlite3")


def test_persisted_stop_is_read_from_same_ledger_snapshot_and_survives_restart(tmp_path):
    ledger = _ledger(tmp_path)
    ledger.place_order("ABC", "BUY", 10, 100)
    before = ledger.open_position_stop_risk()
    assert before["complete"] is False
    assert before["total_stop_risk"] is None
    assert before["unprotected_symbols"] == ["ABC"]

    assert ledger.set_position_stop("abc", 95) == {
        "symbol": "ABC", "stop_price": "95.00", "status": "PROTECTED"
    }
    restarted = _ledger(tmp_path)
    after = restarted.open_position_stop_risk()
    assert after["complete"] is True
    # Average cost includes the 0.1% entry fee: (100.00 + 0.10 - 95.00) * 10.
    assert after["total_stop_risk"] == "51.00"
    assert after["protected_positions"] == [{"symbol": "ABC", "risk_amount": "51.00"}]


def test_stop_must_be_below_long_position_average_cost(tmp_path):
    ledger = _ledger(tmp_path)
    ledger.place_order("ABC", "BUY", 2, 100)
    with pytest.raises(LedgerError, match="below average cost"):
        ledger.set_position_stop("ABC", 100.10)
    with pytest.raises(LedgerError, match="below average cost"):
        ledger.set_position_stop("ABC", 101)


def test_stop_cannot_be_set_for_missing_or_closed_position(tmp_path):
    ledger = _ledger(tmp_path)
    with pytest.raises(LedgerError, match="open position"):
        ledger.set_position_stop("MISSING", 10)


def test_clearing_stop_returns_position_to_unknown_risk_state(tmp_path):
    ledger = _ledger(tmp_path)
    ledger.place_order("ABC", "BUY", 3, 100)
    ledger.set_position_stop("ABC", 90)
    cleared = ledger.set_position_stop("ABC", None)
    assert cleared["status"] == "UNPROTECTED"
    summary = ledger.open_position_stop_risk()
    assert summary["complete"] is False
    assert summary["total_stop_risk"] is None


def test_full_close_clears_stop_before_a_later_reentry(tmp_path):
    ledger = _ledger(tmp_path)
    ledger.place_order("ABC", "BUY", 2, 100)
    ledger.set_position_stop("ABC", 90)

    ledger.place_order("ABC", "SELL", 2, 105)
    closed = ledger.open_position_stop_risk()
    assert closed["complete"] is True
    assert closed["total_stop_risk"] == "0.00"
    assert closed["open_position_count"] == 0

    # A later position in the same symbol is a new risk lifecycle and must
    # not inherit a stale stop anchored to the previous average cost.
    ledger.place_order("ABC", "BUY", 1, 120)
    reopened = ledger.open_position_stop_risk()
    assert reopened["complete"] is False
    assert reopened["total_stop_risk"] is None
    assert reopened["unprotected_symbols"] == ["ABC"]


def test_contract_multiplier_is_persisted_and_applied_to_stop_risk(tmp_path):
    ledger = _ledger(tmp_path)
    ledger.place_order("NIFTY-FUT", "BUY", 2, 100)
    ledger.set_position_stop("NIFTY-FUT", 90)
    assert ledger.open_position_stop_risk()["total_stop_risk"] == "20.20"

    saved = ledger.set_position_multiplier("nifty-fut", "50")
    assert saved == {"symbol": "NIFTY-FUT", "multiplier": "50", "status": "UPDATED"}

    restarted = _ledger(tmp_path)
    summary = restarted.open_position_stop_risk()
    assert summary["complete"] is True
    assert summary["total_stop_risk"] == "1010.00"
    assert summary["protected_positions"] == [
        {"symbol": "NIFTY-FUT", "risk_amount": "1010.00"}
    ]


def test_contract_multiplier_requires_valid_open_position_and_positive_value(tmp_path):
    ledger = _ledger(tmp_path)
    with pytest.raises(LedgerError, match="open position"):
        ledger.set_position_multiplier("MISSING", 10)
    ledger.place_order("ABC", "BUY", 1, 100)
    for invalid in (0, -1, "NaN", "Infinity", 1_000_001):
        with pytest.raises(LedgerError):
            ledger.set_position_multiplier("ABC", invalid)


def test_contract_multiplier_is_cleared_when_position_closes(tmp_path):
    ledger = _ledger(tmp_path)
    ledger.place_order("ABC", "BUY", 1, 100)
    ledger.set_position_stop("ABC", 90)
    ledger.set_position_multiplier("ABC", 25)
    ledger.place_order("ABC", "SELL", 1, 110)
    ledger.place_order("ABC", "BUY", 1, 120)
    summary = ledger.open_position_stop_risk()
    assert summary["complete"] is False
    assert summary["unprotected_symbols"] == ["ABC"]
    ledger.set_position_stop("ABC", 110)
    # Re-entry cost basis includes the 0.1% fee: ₹120.12 - ₹110.00 = ₹10.12 per unit.
    assert ledger.open_position_stop_risk()["total_stop_risk"] == "10.12"

class _TrackingConnection:
    def __init__(self, connection):
        self.connection = connection
        self.closed = False

    def execute(self, *args, **kwargs):
        return self.connection.execute(*args, **kwargs)

    def close(self):
        self.closed = True
        self.connection.close()


def test_stop_risk_snapshot_closes_sqlite_connection(tmp_path, monkeypatch):
    ledger = _ledger(tmp_path)
    ledger.place_order("ABC", "BUY", 1, 100)
    ledger.set_position_stop("ABC", 90)

    tracked = _TrackingConnection(ledger._connect())
    monkeypatch.setattr(ledger, "_connect", lambda: tracked)

    result = ledger.open_position_stop_risk()

    assert result["complete"] is True
    assert tracked.closed is True
