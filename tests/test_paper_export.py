import json

from fastapi.testclient import TestClient

from app import main
from paper_trading.ledger import PaperTradingLedger


def test_export_snapshot_includes_full_history_beyond_recent_orders(tmp_path):
    ledger = PaperTradingLedger(tmp_path / "paper.sqlite3", starting_cash=1000)
    for index in range(205):
        ledger.place_order("ABC", "BUY", 1, 1, client_order_id=f"batch-{index}")

    snapshot = ledger.export_snapshot()

    assert snapshot["format"] == "finai.paper-trading-backup"
    assert snapshot["schema_version"] == 3
    assert snapshot["order_count"] == 205
    assert len(snapshot["order_history"]) == 205
    assert [item["order_id"] for item in snapshot["order_history"]] == list(range(1, 206))
    assert snapshot["account"]["mode"] == "PAPER_TRADING"
    assert snapshot["account"]["cash_balance"] == "795.00"
    assert snapshot["order_history"][0]["symbol"] == "ABC"
    assert snapshot["order_history"][0]["client_order_id"] == "batch-0"
    assert len(snapshot["order_history"][0]["request_hash"]) == 64
    assert snapshot["order_history"][0]["fee_rate"] == "0.001"
    assert snapshot["order_history"][0]["cash_balance_after"] == "999.00"
    assert snapshot["order_history"][-1]["side"] == "BUY"
    assert "db_path" not in snapshot
    assert "credentials" not in snapshot
    assert snapshot["exported_at_utc"].endswith("+00:00")


def test_export_api_sets_download_header_and_returns_backup(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "paper-api.sqlite3", starting_cash=25000)
    ledger.place_order("NIFTY", "BUY", 2, 100)
    monkeypatch.setattr(main, "get_paper_ledger", lambda: ledger)

    response = TestClient(main.app).get("/api/v1/paper-trading/export")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.headers["content-disposition"] == 'attachment; filename="finai-paper-trading-backup.json"'
    data = response.json()
    assert data["schema_version"] == 3
    assert data["order_count"] == 1
    assert data["account"]["cash_balance"] == "24799.80"
    assert data["order_history"][0]["symbol"] == "NIFTY"
    assert data["order_history"][0]["client_order_id"] is None
    assert data["order_history"][0]["request_hash"] is None
    assert data["notes"] and "Restore/import is supported" in data["notes"][-1]
    assert data["account"]["starting_cash"] == "25000.00"
