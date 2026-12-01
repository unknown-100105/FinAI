"""Tests for the persisted paper-trading order-entry pause control."""
from fastapi.testclient import TestClient
import pytest

from app import main
from paper_trading.ledger import LedgerError, PaperTradingLedger, PaperTradingPausedError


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
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    client = TestClient(main.app)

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
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    client = TestClient(main.app)
    extra = client.post("/api/v1/paper-trading/control", json={"enabled": False, "extra": "not allowed"})
    assert extra.status_code == 422
    too_long = client.post("/api/v1/paper-trading/control", json={"enabled": False, "reason": "x" * 161})
    assert too_long.status_code == 422
    with pytest.raises(LedgerError, match="reason"):
        ledger.set_trading_enabled(False, reason="line 1\\nline 2")
