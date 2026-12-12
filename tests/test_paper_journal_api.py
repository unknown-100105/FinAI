from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import main
from paper_trading.ledger import PaperTradingLedger


def _client(monkeypatch, ledger):
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    monkeypatch.setattr(main, "_paper_journal", None)
    isolated = FastAPI()
    isolated.include_router(main.app.router)
    return TestClient(isolated)


def test_journal_api_create_list_update_attribution_and_export(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "journal-api.sqlite3", starting_cash=10000)
    client = _client(monkeypatch, ledger)
    buy = client.post("/api/v1/paper-trading/orders", json={"symbol": "ABC", "side": "BUY", "quantity": 2, "price": 100})
    sell = client.post("/api/v1/paper-trading/orders", json={"symbol": "ABC", "side": "SELL", "quantity": 2, "price": 120})
    assert buy.status_code == sell.status_code == 200
    ids = [buy.json()["order"]["order_id"], sell.json()["order"]["order_id"]]
    created = client.post("/api/v1/paper-trading/journal", json={
        "order_ids": ids, "strategy_id": "trend_following", "setup": "Breakout retest",
        "thesis": "Price held the prior resistance after a retest.", "tags": ["planned"],
    })
    assert created.status_code == 200
    assert created.json()["entry"]["status"] == "CLOSED"
    assert client.get("/api/v1/paper-trading/journal").json()["entries"][0]["journal_id"] == created.json()["entry"]["journal_id"]
    updated = client.post("/api/v1/paper-trading/journal/" + str(created.json()["entry"]["journal_id"]) + "/update", json={"rating": 5, "lesson": "Wait for confirmation."})
    assert updated.status_code == 200
    assert updated.json()["entry"]["rating"] == 5
    attribution = client.get("/api/v1/paper-trading/attribution")
    assert attribution.status_code == 200
    assert attribution.json()["by_strategy"][0]["label"] == "trend_following"
    assert client.get("/api/v1/paper-trading/journal/export").json()["entry_count"] == 1


def test_journal_api_rejects_invalid_order_links_and_extra_fields(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "journal-api-invalid.sqlite3")
    client = _client(monkeypatch, ledger)
    extra = client.post("/api/v1/paper-trading/journal", json={"order_ids": [1], "strategy_id": "manual", "provider_key": "no"})
    assert extra.status_code == 422
    missing = client.post("/api/v1/paper-trading/journal", json={"order_ids": [999], "strategy_id": "manual"})
    assert missing.status_code == 422
    boolean_id = client.post("/api/v1/paper-trading/journal", json={"order_ids": [True], "strategy_id": "manual"})
    assert boolean_id.status_code == 422
    assert client.get("/api/v1/paper-trading/journal/999").status_code == 404


def test_journal_api_requires_one_symbol_and_returns_conflict_for_reused_orders(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "journal-api-conflict.sqlite3", starting_cash=10000)
    client = _client(monkeypatch, ledger)
    first = client.post("/api/v1/paper-trading/orders", json={"symbol": "ABC", "side": "BUY", "quantity": 1, "price": 100}).json()["order"]
    other = client.post("/api/v1/paper-trading/orders", json={"symbol": "XYZ", "side": "BUY", "quantity": 1, "price": 100}).json()["order"]
    mixed = client.post("/api/v1/paper-trading/journal", json={"order_ids": [first["order_id"], other["order_id"]], "strategy_id": "manual"})
    assert mixed.status_code == 422
    created = client.post("/api/v1/paper-trading/journal", json={"order_ids": [first["order_id"]], "strategy_id": "manual"})
    assert created.status_code == 200
    duplicate = client.post("/api/v1/paper-trading/journal", json={"order_ids": [first["order_id"]], "strategy_id": "momentum"})
    assert duplicate.status_code == 409
