"""Tests for the persisted paper-trading order-entry pause control."""
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
import sqlite3

from app import main
from paper_trading.ledger import LedgerError, PaperTradingLedger, PaperTradingPausedError



def _isolated_paper_client(monkeypatch, ledger):
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    isolated_app = FastAPI()
    isolated_app.include_router(main.app.router)
    return TestClient(isolated_app)


def test_control_defaults_active_and_pause_survives_reopen(tmp_path):
    path = tmp_path / "control-persist.sqlite3"
    ledger = PaperTradingLedger(path, starting_cash=1000)
    assert ledger.control_status()["enabled"] is True
    assert ledger.control_status()["status"] == "ACTIVE"

    paused = ledger.set_trading_enabled(False, reason="Manual pause")
    assert paused["enabled"] is False
    assert paused["reason"] == "Manual pause"

    reopened = PaperTradingLedger(path)
    status = reopened.control_status()
    assert status["enabled"] is False
    assert status["status"] == "PAUSED"
    assert status["reason"] == "Manual pause"


@pytest.mark.parametrize("side", ["BUY", "SELL"])
def test_pause_blocks_new_orders_without_changing_account(tmp_path, side):
    ledger = PaperTradingLedger(tmp_path / f"pause-{side}.sqlite3", starting_cash=1000)
    ledger.place_order("ABC", "BUY", 2, 10)
    ledger.set_trading_enabled(False, reason="Test safety stop")
    before = ledger.portfolio()
    before_orders = ledger.orders(200)

    with pytest.raises(PaperTradingPausedError, match="paused"):
        ledger.place_order("ABC", side, 1, 10)

    assert ledger.portfolio() == before
    assert ledger.orders(200) == before_orders


def test_reset_and_restore_preserve_paused_control(tmp_path):
    source = PaperTradingLedger(tmp_path / "source-control.sqlite3", starting_cash=2500)
    source.place_order("ABC", "BUY", 2, 10)
    backup = source.export_snapshot()

    target = PaperTradingLedger(tmp_path / "target-control.sqlite3", starting_cash=9000)
    target.set_trading_enabled(False, reason="Keep paused during restore")
    target.reset()
    assert target.control_status()["enabled"] is False
    target.restore_snapshot(backup)
    assert target.control_status()["enabled"] is False
    assert target.control_status()["reason"] == "Keep paused during restore"


def test_pause_endpoint_does_not_require_confirmation_and_resume_does(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "api-control.sqlite3", starting_cash=1000)
    client = _isolated_paper_client(monkeypatch, ledger)

    status = client.get("/api/v1/paper-trading/control")
    assert status.status_code == 200
    assert status.json()["enabled"] is True

    pause = client.post("/api/v1/paper-trading/control", json={"enabled": False, "reason": "Paused via API"})
    assert pause.status_code == 200
    assert pause.json()["status"] == "PAUSED"

    rejected = client.post("/api/v1/paper-trading/orders", json={"symbol": "ABC", "side": "BUY", "quantity": 1, "price": 10})
    assert rejected.status_code == 423
    assert "paused" in rejected.text.lower()

    unconfirmed = client.post("/api/v1/paper-trading/control", json={"enabled": True})
    assert unconfirmed.status_code == 400

    resume = client.post("/api/v1/paper-trading/control", json={"enabled": True, "confirm": True})
    assert resume.status_code == 200
    assert resume.json()["enabled"] is True
    order = client.post("/api/v1/paper-trading/orders", json={"symbol": "ABC", "side": "BUY", "quantity": 1, "price": 10})
    assert order.status_code == 200


def test_control_api_rejects_unknown_fields_and_invalid_reason(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "api-control-validation.sqlite3")
    client = _isolated_paper_client(monkeypatch, ledger)
    extra = client.post("/api/v1/paper-trading/control", json={"enabled": False, "extra": "not allowed"})
    assert extra.status_code == 422
    too_long = client.post("/api/v1/paper-trading/control", json={"enabled": False, "reason": "x" * 161})
    assert too_long.status_code == 422
    with pytest.raises(LedgerError, match="reason"):
        ledger.set_trading_enabled(False, reason="line 1\nline 2")



def test_drawdown_guard_marks_all_positions_and_persists_trigger(tmp_path):
    path = tmp_path / "drawdown-guard.sqlite3"
    ledger = PaperTradingLedger(path, starting_cash=1000)
    ledger.configure_drawdown_guard(10)
    ledger.place_order("ABC", "BUY", 5, 100)
    marked = ledger.mark_to_market({"ABC": 80})
    assert marked["status"] == "MARKED"
    assert marked["risk_controls"]["status"] == "TRIGGERED"
    assert float(marked["risk_controls"]["current_drawdown_percent"]) >= 10
    status = ledger.control_status()
    assert status["enabled"] is False
    assert status["risk_reducing_sells"] is True
    assert status["drawdown_guard"]["last_mark_source"] == "USER_SUPPLIED_PRICES"
    reopened = PaperTradingLedger(path)
    assert reopened.control_status()["drawdown_guard"]["status"] == "TRIGGERED"
    with pytest.raises(PaperTradingPausedError, match="drawdown guard"):
        reopened.set_trading_enabled(True)
    with pytest.raises(PaperTradingPausedError, match="paused"):
        reopened.place_order("ABC", "BUY", 1, 80)
    sell = reopened.place_order("ABC", "SELL", 5, 80)
    assert sell["status"] == "FILLED_SIMULATED"
    assert reopened.portfolio()["positions"] == []


def test_drawdown_guard_requires_flat_account_before_acknowledgement(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "drawdown-ack.sqlite3", starting_cash=1000)
    ledger.configure_drawdown_guard(10)
    ledger.place_order("ABC", "BUY", 5, 100)
    ledger.mark_to_market({"ABC": 80})
    with pytest.raises(LedgerError, match="Close all open"):
        ledger.acknowledge_drawdown_guard(confirm=True)
    ledger.place_order("ABC", "SELL", 5, 80)
    resumed = ledger.acknowledge_drawdown_guard(confirm=True)
    assert resumed["enabled"] is True
    assert resumed["drawdown_guard"]["status"] == "ARMED"
    assert resumed["drawdown_guard"]["triggered_at"] is None
    assert resumed["drawdown_guard"]["current_drawdown_percent"] == "0.00"


def test_drawdown_guard_rejects_partial_unknown_and_invalid_marks(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "drawdown-marks.sqlite3", starting_cash=1000)
    ledger.place_order("ABC", "BUY", 1, 100)
    ledger.place_order("XYZ", "BUY", 1, 100)
    with pytest.raises(LedgerError, match="complete mark set"):
        ledger.mark_to_market({"ABC": 90})
    with pytest.raises(LedgerError, match="complete mark set"):
        ledger.mark_to_market({"ABC": 90, "XYZ": 90, "UNKNOWN": 1})
    with pytest.raises(LedgerError, match="greater than zero"):
        ledger.mark_to_market({"ABC": 90, "XYZ": 0})
    assert ledger.drawdown_guard_status()["status"] == "DISABLED"


def test_manual_pause_still_blocks_risk_reducing_sells(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "manual-pause-sell.sqlite3", starting_cash=1000)
    ledger.place_order("ABC", "BUY", 1, 100)
    ledger.set_trading_enabled(False, reason="Manual pause")
    with pytest.raises(PaperTradingPausedError):
        ledger.place_order("ABC", "SELL", 1, 100)


def test_paper_drawdown_api_configures_marks_and_requires_confirmation(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "drawdown-api.sqlite3", starting_cash=1000)
    client = _isolated_paper_client(monkeypatch, ledger)
    configured = client.post("/api/v1/paper-trading/risk/drawdown-guard", json={"max_drawdown_percent": 10})
    assert configured.status_code == 200
    assert configured.json()["drawdown_guard"]["status"] == "ARMED"
    assert client.post("/api/v1/paper-trading/orders", json={"symbol": "ABC", "side": "BUY", "quantity": 5, "price": 100}).status_code == 200
    missing = client.post("/api/v1/paper-trading/mark-to-market", json={"prices": {}})
    assert missing.status_code == 422
    marked = client.post("/api/v1/paper-trading/mark-to-market", json={"prices": {"ABC": 80}})
    assert marked.status_code == 200
    assert marked.json()["risk_controls"]["status"] == "TRIGGERED"
    assert client.post("/api/v1/paper-trading/risk/acknowledge", json={"confirm": False}).status_code == 400
    assert client.post("/api/v1/paper-trading/risk/acknowledge", json={"confirm": True}).status_code == 409
    sell = client.post("/api/v1/paper-trading/orders", json={"symbol": "ABC", "side": "SELL", "quantity": 5, "price": 80})
    assert sell.status_code == 200
    acknowledged = client.post("/api/v1/paper-trading/risk/acknowledge", json={"confirm": True})
    assert acknowledged.status_code == 200
    assert acknowledged.json()["drawdown_guard"]["status"] == "ARMED"


def test_drawdown_guard_api_rejects_invalid_threshold_and_unknown_fields(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "drawdown-validation.sqlite3")
    client = _isolated_paper_client(monkeypatch, ledger)
    invalid = client.post("/api/v1/paper-trading/risk/drawdown-guard", json={"max_drawdown_percent": 100.01})
    assert invalid.status_code == 422
    extra = client.post("/api/v1/paper-trading/risk/drawdown-guard", json={"max_drawdown_percent": 5, "provider_key": "forbidden"})
    assert extra.status_code == 422


def test_drawdown_guard_rejects_sub_cent_threshold(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "drawdown-subcent.sqlite3", starting_cash=1000)
    with pytest.raises(LedgerError, match="at least 0.01"):
        ledger.configure_drawdown_guard("0.001")



def test_drawdown_guard_reset_clears_latch_but_keeps_pause_explicit(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "drawdown-reset.sqlite3", starting_cash=1000)
    ledger.configure_drawdown_guard(10)
    ledger.place_order("ABC", "BUY", 5, 100)
    ledger.mark_to_market({"ABC": 80})
    assert ledger.control_status()["drawdown_guard"]["status"] == "TRIGGERED"

    ledger.reset()
    status = ledger.control_status()
    assert status["enabled"] is False
    assert status["risk_reducing_sells"] is False
    assert status["drawdown_guard"]["status"] == "ARMED"
    assert "Reset after drawdown guard" in status["reason"]
    assert ledger.set_trading_enabled(True)["enabled"] is True


def test_legacy_paper_control_schema_migrates_without_losing_pause(tmp_path):
    path = tmp_path / "legacy-control.sqlite3"
    with sqlite3.connect(path) as con:
        con.executescript("""
            CREATE TABLE paper_account (
                account_id INTEGER PRIMARY KEY CHECK (account_id=1),
                cash_balance TEXT NOT NULL
            );
            INSERT INTO paper_account(account_id,cash_balance) VALUES (1,'1000.00');
            CREATE TABLE paper_trading_control (
                control_id INTEGER PRIMARY KEY CHECK (control_id=1),
                enabled INTEGER NOT NULL CHECK (enabled IN (0,1)),
                reason TEXT,
                updated_at TEXT NOT NULL
            );
            INSERT INTO paper_trading_control(control_id,enabled,reason,updated_at)
            VALUES (1,0,'Legacy manual pause','2026-01-01T00:00:00+00:00');
        """)
    ledger = PaperTradingLedger(path, starting_cash=1000)
    status = ledger.control_status()
    assert status["enabled"] is False
    assert status["reason"] == "Legacy manual pause"
    assert status["risk_reducing_sells"] is False
    assert status["drawdown_guard"]["status"] == "DISABLED"


def test_user_marks_are_reported_as_simulated_not_live_prices(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "mark-source.sqlite3", starting_cash=1000)
    ledger.place_order("ABC", "BUY", 1, 100)
    marked = ledger.mark_to_market({"ABC": 95})
    assert marked["portfolio"]["price_source"] == "user_supplied_marks"
    assert "never live quotes" in marked["portfolio"]["disclaimer"]
