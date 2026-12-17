import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import main
from paper_trading.ledger import PaperTradingLedger


def client_for(monkeypatch, ledger):
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    isolated = FastAPI()
    isolated.include_router(main.app.router)
    return TestClient(isolated)


def test_stop_budget_api_configures_and_enforces_protected_buy(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "stop-budget-api.sqlite3")
    client = client_for(monkeypatch, ledger)

    configured = client.put(
        "/api/v1/paper-trading/risk/stop-budget",
        json={"max_open_stop_risk": "50"},
    )
    assert configured.status_code == 200
    assert configured.json()["enabled"] is True

    rejected = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "BUY", "quantity": 10, "price": 100,
    })
    assert rejected.status_code == 400
    assert "risk is unknown" in rejected.json()["detail"]
    assert client.get("/api/v1/paper-trading/portfolio").json()["positions"] == []

    accepted = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "BUY", "quantity": 10, "price": 100,
        "stop_price": 96,
    })
    assert accepted.status_code == 200
    assert accepted.json()["order"]["status"] == "FILLED_SIMULATED"
    status = client.get("/api/v1/paper-trading/risk/stop-budget")
    assert status.status_code == 200
    assert status.json()["current_open_stop_risk"] == "41.00"
    assert status.json()["within_budget"] is True


def test_stop_budget_api_rejects_over_budget_order_and_rolls_back(tmp_path, monkeypatch):
    db_path = tmp_path / "stop-budget-over-api.sqlite3"
    ledger = PaperTradingLedger(db_path)
    client = client_for(monkeypatch, ledger)
    client.put("/api/v1/paper-trading/risk/stop-budget", json={"max_open_stop_risk": "40"})

    response = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "BUY", "quantity": 10, "price": 100,
        "stop_price": 95, "client_order_id": "api-over-budget",
    })
    assert response.status_code == 400
    assert "exceeds configured budget" in response.json()["detail"]
    assert client.get("/api/v1/paper-trading/portfolio").json()["positions"] == []

    # Verify the HTTP route did not translate the ledger rejection after
    # leaving tentative writes behind. Inspect persisted state independently
    # of the ledger's read helpers so the test covers the API-to-SQLite path.
    with sqlite3.connect(db_path) as con:
        cash = con.execute(
            "SELECT cash_balance FROM paper_account WHERE account_id=1"
        ).fetchone()[0]
        positions = con.execute("SELECT COUNT(*) FROM paper_positions").fetchone()[0]
        stops = con.execute("SELECT COUNT(*) FROM paper_position_stops").fetchone()[0]
        orders = con.execute("SELECT COUNT(*) FROM paper_orders").fetchone()[0]
        idempotency = con.execute(
            "SELECT COUNT(*) FROM paper_orders WHERE client_order_id=?",
            ("api-over-budget",),
        ).fetchone()[0]

    assert cash == "1000000.00"
    assert positions == stops == orders == idempotency == 0
    status = client.get("/api/v1/paper-trading/risk/stop-budget")
    assert status.status_code == 200
    assert status.json()["current_open_stop_risk"] == "0.00"
    assert status.json()["within_budget"] is True


def test_stop_budget_api_requires_complete_existing_risk(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "stop-budget-existing-api.sqlite3")
    client = client_for(monkeypatch, ledger)
    assert client.post("/api/v1/paper-trading/orders", json={
        "symbol": "OLD", "side": "BUY", "quantity": 1, "price": 100,
    }).status_code == 200
    client.put("/api/v1/paper-trading/risk/stop-budget", json={"max_open_stop_risk": "1000"})

    response = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "NEW", "side": "BUY", "quantity": 1, "price": 100,
        "stop_price": 90,
    })
    assert response.status_code == 400
    assert "Protect every open position" in response.json()["detail"]


def test_stop_budget_api_rejects_extra_fields_and_sell_stop(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "stop-budget-validation-api.sqlite3")
    client = client_for(monkeypatch, ledger)
    invalid = client.put("/api/v1/paper-trading/risk/stop-budget", json={
        "max_open_stop_risk": 100, "unexpected": True,
    })
    assert invalid.status_code == 422

    response = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "SELL", "quantity": 1, "price": 100,
        "stop_price": 90,
    })
    assert response.status_code == 400


def test_stop_api_cannot_bypass_active_budget_by_widening_or_clearing(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "stop-budget-stop-api.sqlite3")
    client = client_for(monkeypatch, ledger)
    client.put("/api/v1/paper-trading/risk/stop-budget", json={"max_open_stop_risk": "51"})
    created = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "BUY", "quantity": 10, "price": 100,
        "stop_price": 95,
    })
    assert created.status_code == 200

    widened = client.put("/api/v1/paper-trading/positions/ABC/stop", json={"stop_price": 92})
    # Stop-management endpoints map ledger validation errors to HTTP 422.
    assert widened.status_code == 422
    assert "exceeds configured budget" in widened.json()["detail"]

    cleared = client.delete("/api/v1/paper-trading/positions/ABC/stop")
    assert cleared.status_code == 422
    assert "disable the budget explicitly" in cleared.json()["detail"]

    status = client.get("/api/v1/paper-trading/risk/stop-budget")
    assert status.json()["current_open_stop_risk"] == "51.00"
    assert status.json()["complete"] is True


def test_lowering_budget_below_open_risk_blocks_buys_but_allows_risk_reduction(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "stop-budget-reduction-api.sqlite3")
    client = client_for(monkeypatch, ledger)

    assert client.put(
        "/api/v1/paper-trading/risk/stop-budget",
        json={"max_open_stop_risk": "51"},
    ).status_code == 200
    opened = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "BUY", "quantity": 10, "price": 100,
        "stop_price": 95,
    })
    assert opened.status_code == 200

    lowered = client.put(
        "/api/v1/paper-trading/risk/stop-budget",
        json={"max_open_stop_risk": "25"},
    )
    assert lowered.status_code == 200
    assert lowered.json()["current_open_stop_risk"] == "51.00"
    assert lowered.json()["within_budget"] is False

    blocked = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "NEW", "side": "BUY", "quantity": 1, "price": 10,
        "stop_price": 9,
    })
    assert blocked.status_code == 400
    assert "exceeds configured budget" in blocked.json()["detail"]

    # The budget is an entry gate, not a lock that prevents risk reduction.
    reduced = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "ABC", "side": "SELL", "quantity": 6, "price": 100,
    })
    assert reduced.status_code == 200
    status = client.get("/api/v1/paper-trading/risk/stop-budget")
    assert status.status_code == 200
    assert status.json()["current_open_stop_risk"] == "20.40"
    assert status.json()["within_budget"] is True
    portfolio = client.get("/api/v1/paper-trading/portfolio").json()
    assert portfolio["positions"][0]["quantity"] == "4.00000000"
