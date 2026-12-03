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
