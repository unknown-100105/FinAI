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


def test_paper_trading_statistics_api_reports_realized_performance(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "api-statistics.sqlite3", 10000)
    ledger.place_order("NIFTY", "BUY", 2, 100)
    ledger.place_order("NIFTY", "SELL", 1, 120)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.get("/api/v1/paper-trading/summary")
    assert response.status_code == 200
    stats = response.json()
    assert stats["mode"] == "PAPER_TRADING"
    assert stats["order_count"] == 2
    assert stats["buy_count"] == 1
    assert stats["sell_count"] == 1
    assert stats["winning_sells"] == 1
    assert stats["win_rate_percent"] == "100.00"
    assert stats["total_realized_pl"] == "19.78"
    assert stats["total_fees"] == "0.32"
    assert stats["gross_turnover"] == "320.00"
    assert stats["per_symbol"][0]["symbol"] == "NIFTY"
