from fastapi.testclient import TestClient

from app import main
from paper_trading.ledger import PaperTradingLedger


def _snapshot(path):
    source = PaperTradingLedger(path, starting_cash=5000)
    source.place_order("ABC", "BUY", 5, 100, fee_rate="0.001")
    source.place_order("ABC", "SELL", 1, 125, fee_rate="0.002")
    return source.export_snapshot()


def test_import_requires_confirmation_and_valid_backup(tmp_path, monkeypatch):
    backup = _snapshot(tmp_path / "source.db")
    ledger = PaperTradingLedger(tmp_path / "target.db", starting_cash=7500)
    ledger.place_order("KEEP", "BUY", 1, 50)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    client = TestClient(main.app)

    rejected = client.post("/api/v1/paper-trading/import", json={"snapshot": backup, "confirm": False})
    assert rejected.status_code == 400
    assert ledger.orders()[0]["symbol"] == "KEEP"

    restored = client.post("/api/v1/paper-trading/import", json={"snapshot": backup, "confirm": True})
    assert restored.status_code == 200
    assert restored.json()["status"] == "RESTORED"
    assert restored.json()["starting_cash"] == "5000.00"
    assert ledger.statistics()["starting_cash"] == "5000.00"


def test_import_invalid_backup_is_rejected_without_changes(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "target-invalid.db", starting_cash=10000)
    ledger.place_order("KEEP", "BUY", 1, 100)
    before = ledger.export_snapshot()
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    client = TestClient(main.app)

    response = client.post("/api/v1/paper-trading/import", json={"snapshot": {"format": "bad"}, "confirm": True})
    assert response.status_code == 422
    after = ledger.export_snapshot()
    assert after["account"] == before["account"]
    assert after["order_history"] == before["order_history"]
