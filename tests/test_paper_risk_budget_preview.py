from fastapi.testclient import TestClient

from app import main
from paper_trading.ledger import PaperTradingLedger


client = TestClient(main.app)


def test_paper_risk_preview_uses_live_local_ledger_equity_without_creating_orders(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "risk-preview.sqlite3", starting_cash=50_000)
    ledger.place_order("NIFTYETF", "BUY", 2, 100)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "open_risk_amount": 100,
        "max_position_percent": 20,
        "candidates": [{
            "symbol": "BANKETF",
            "entry_price": 200,
            "stop_price": 190,
            "expected_edge_bps": 80,
            "estimated_cost_bps": 10,
            "confidence": 0.8,
        }],
    })

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["account_equity"] == 49_999.8
    assert body["portfolio_risk_budget"] == 500.0
    assert body["existing_open_risk"] == 100
    assert body["preview_only"] is True
    assert body["orders_created"] == 0
    assert body["live_execution"] is False
    assert body["allocations"][0]["decision"] == "PAPER_SIZING_CANDIDATE"
    assert len(ledger.orders(100)) == 1


def test_paper_risk_preview_fails_closed_when_simulator_is_paused(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "paused-risk-preview.sqlite3", starting_cash=25_000)
    ledger.set_trading_enabled(False, reason="Manual pause")
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "ABC", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100, "estimated_cost_bps": 5,
        }],
    })

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "HALTED"
    assert body["allocations"][0]["decision"] == "NO_TRADE"
    assert body["allocations"][0]["reason"] == "KILL_SWITCH_OR_DRAWDOWN_LIMIT"
    assert body["orders_created"] == 0


def test_paper_risk_preview_rejects_unexpected_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "_paper_ledger", PaperTradingLedger(tmp_path / "strict-risk-preview.sqlite3", 10_000))
    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "unexpected_live_order": True,
        "candidates": [{
            "symbol": "ABC", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    })
    assert response.status_code == 422


def test_paper_risk_preview_requires_explicit_existing_open_risk(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "_paper_ledger", PaperTradingLedger(tmp_path / "missing-open-risk.sqlite3", 10_000))
    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "candidates": [{
            "symbol": "ABC", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    })
    assert response.status_code == 422
