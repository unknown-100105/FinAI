from fastapi.testclient import TestClient
from app import main
from paper_trading.ledger import PaperTradingLedger

client = TestClient(main.app)


def test_paper_trading_order_api_uses_local_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "_paper_ledger", PaperTradingLedger(tmp_path / "api-paper.sqlite3", 50000))
    buy = client.post("/api/v1/paper-trading/orders", json={"symbol": "NIFTYETF", "side": "BUY", "quantity": 2, "price": 100})
    assert buy.status_code == 200
    assert buy.json()["status"] == "FILLED_SIMULATED"
    portfolio = client.get("/api/v1/paper-trading/portfolio").json()
    assert portfolio["cash_balance"] == "49799.80"
    assert portfolio["equity"] == "49999.80"
    orders = client.get("/api/v1/paper-trading/orders").json()["orders"]
    assert len(orders) == 1
    assert orders[0]["side"] == "BUY"


def test_api_rejects_unconfirmed_reset_and_invalid_orders(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "_paper_ledger", PaperTradingLedger(tmp_path / "api-reset.sqlite3", 25000))
    assert client.post("/api/v1/paper-trading/reset", json={"confirm": False}).status_code == 400
    assert client.post("/api/v1/paper-trading/orders", json={"symbol": "BAD SYMBOL", "side": "BUY", "quantity": 1, "price": 100}).status_code == 400
    reset = client.post("/api/v1/paper-trading/reset", json={"confirm": True})
    assert reset.status_code == 200
    assert reset.json()["cash_balance"] == "25000.00"
