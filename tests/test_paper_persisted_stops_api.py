from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import main
from paper_trading.ledger import PaperTradingLedger


def _client(monkeypatch, ledger):
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    isolated = FastAPI()
    isolated.include_router(main.app.router)
    return TestClient(isolated)


def test_persisted_stop_api_updates_and_reports_ledger_risk(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "stops-api.sqlite3")
    client = _client(monkeypatch, ledger)
    order = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "BUY", "quantity": 4, "price": 100,
    })
    assert order.status_code == 200

    before = client.get("/api/v1/paper-trading/risk/stop-summary")
    assert before.status_code == 200
    assert before.json()["complete"] is False
    assert before.json()["total_stop_risk"] is None

    updated = client.put("/api/v1/paper-trading/positions/ABC/stop", json={"stop_price": 90})
    assert updated.status_code == 200
    assert updated.json()["risk"]["complete"] is True
    assert updated.json()["risk"]["total_stop_risk"] == "40.40"

    cleared = client.delete("/api/v1/paper-trading/positions/ABC/stop")
    assert cleared.status_code == 200
    assert cleared.json()["risk"]["total_stop_risk"] is None


def test_persisted_stop_api_rejects_invalid_or_missing_positions(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "stops-api-invalid.sqlite3")
    client = _client(monkeypatch, ledger)
    assert client.put("/api/v1/paper-trading/positions/MISSING/stop", json={"stop_price": 1}).status_code == 422
    client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "BUY", "quantity": 1, "price": 100,
    })
    assert client.put("/api/v1/paper-trading/positions/ABC/stop", json={"stop_price": 100.10}).status_code == 422
    assert client.put("/api/v1/paper-trading/positions/ABC/stop", json={"stop_price": 0}).status_code == 422


def test_contract_multiplier_api_updates_persisted_stop_risk(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "multiplier-api.sqlite3")
    client = _client(monkeypatch, ledger)
    order = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "BANKNIFTY-FUT", "side": "BUY", "quantity": 2, "price": 100,
    })
    assert order.status_code == 200
    stop = client.put("/api/v1/paper-trading/positions/BANKNIFTY-FUT/stop", json={"stop_price": 90})
    assert stop.status_code == 200
    updated = client.put(
        "/api/v1/paper-trading/positions/BANKNIFTY-FUT/multiplier",
        json={"multiplier": 25},
    )
    assert updated.status_code == 200
    assert updated.json()["contract"]["multiplier"] == "25"
    assert updated.json()["risk"]["total_stop_risk"] == "505.00"


def test_contract_multiplier_api_rejects_unknown_position_and_extra_fields(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "multiplier-api-invalid.sqlite3")
    client = _client(monkeypatch, ledger)
    missing = client.put(
        "/api/v1/paper-trading/positions/MISSING/multiplier",
        json={"multiplier": 10},
    )
    assert missing.status_code == 422
    client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "BUY", "quantity": 1, "price": 100,
    })
    invalid = client.put(
        "/api/v1/paper-trading/positions/ABC/multiplier",
        json={"multiplier": 0, "unexpected": True},
    )
    assert invalid.status_code == 422


def test_multiplier_api_cannot_bypass_active_stop_risk_budget(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "multiplier-budget-api.sqlite3")
    client = _client(monkeypatch, ledger)
    configured = client.put(
        "/api/v1/paper-trading/risk/stop-budget",
        json={"max_open_stop_risk": "505"},
    )
    assert configured.status_code == 200
    order = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "FUT", "side": "BUY", "quantity": 2, "price": 100,
        "stop_price": 90,
    })
    assert order.status_code == 200

    allowed = client.put(
        "/api/v1/paper-trading/positions/FUT/multiplier",
        json={"multiplier": 25},
    )
    assert allowed.status_code == 200
    assert allowed.json()["risk"]["total_stop_risk"] == "505.00"

    rejected = client.put(
        "/api/v1/paper-trading/positions/FUT/multiplier",
        json={"multiplier": 26},
    )
    assert rejected.status_code == 422
    assert "exceeds configured budget" in rejected.json()["detail"]
    status = client.get("/api/v1/paper-trading/risk/stop-budget")
    assert status.json()["current_open_stop_risk"] == "505.00"
