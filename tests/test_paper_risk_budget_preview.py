from fastapi.testclient import TestClient

from app import main
from paper_trading.ledger import PaperTradingLedger


client = TestClient(main.app)


def test_paper_risk_preview_uses_live_local_ledger_equity_without_creating_orders(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "risk-preview.sqlite3", starting_cash=50_000)
    ledger.place_order("NIFTYETF", "BUY", 2, 100, stop_price=50)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "open_risk_amount": 100.2,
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
    assert body["existing_open_risk"] == 100.2
    assert body["open_risk_source"] == "PERSISTED_PAPER_LEDGER"
    assert body["ledger_open_risk"]["complete"] is True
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


def test_paper_risk_preview_derives_zero_open_risk_for_empty_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "_paper_ledger", PaperTradingLedger(tmp_path / "empty-open-risk.sqlite3", 10_000))
    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "candidates": [{
            "symbol": "ABC", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    })
    assert response.status_code == 200, response.text
    assert response.json()["existing_open_risk"] == 0
    assert response.json()["open_risk_source"] == "PERSISTED_PAPER_LEDGER"


def test_paper_risk_preview_fails_closed_for_unprotected_existing_position(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "unknown-open-risk.sqlite3", 10_000)
    ledger.place_order("OLD", "BUY", 1, 100)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "candidates": [{
            "symbol": "NEW", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    })
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "OPEN_RISK_INCOMPLETE"
    assert response.json()["detail"]["unprotected_symbols"] == ["OLD"]


def test_paper_risk_preview_rejects_forged_existing_open_risk(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "forged-open-risk.sqlite3", 10_000)
    ledger.place_order("OLD", "BUY", 1, 100, stop_price=90)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "open_risk_amount": 0,
        "candidates": [{
            "symbol": "NEW", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    })
    assert response.status_code == 409
    assert "does not match the persisted ledger" in response.json()["detail"]



def test_paper_risk_preview_applies_persisted_sector_ceiling(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "sector-preview.sqlite3", starting_cash=50_000)
    ledger.place_order("OLD", "BUY", 50, 100, stop_price=99)
    ledger.set_instrument_metadata("OLD", sector="BANKS")
    ledger.configure_concentration_limits(20, 100)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "max_position_percent": 50,
        "candidates": [{
            "symbol": "NEW", "sector": "banks",
            "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100, "estimated_cost_bps": 5,
            "confidence": 0.9,
        }],
    })

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["persisted_sector_controls"]["sector_limit_enabled"] is True
    assert body["allocations"][0]["notional"] <= 5_000
    assert body["allocations"][0]["decision"] == "PAPER_SIZING_CANDIDATE"
    assert body["orders_created"] == 0


def test_paper_risk_preview_requires_sector_when_persisted_sector_cap_active(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "sector-required.sqlite3", starting_cash=50_000)
    ledger.configure_concentration_limits(25, 100)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "candidates": [{
            "symbol": "NEW", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    })

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "CANDIDATE_SECTOR_REQUIRED"


def test_paper_risk_preview_blocks_new_sizing_when_existing_sector_breached(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "sector-breach.sqlite3", starting_cash=50_000)
    ledger.place_order("OLD", "BUY", 150, 100, stop_price=90)
    ledger.set_instrument_metadata("OLD", sector="BANKS")
    ledger.configure_concentration_limits(20, 100)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "candidates": [{
            "symbol": "NEW", "sector": "BANKS",
            "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    })

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "EXISTING_SECTOR_EXPOSURE_BREACH"


def test_paper_risk_preview_applies_persisted_issuer_ceiling(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "issuer-preview.sqlite3", starting_cash=50_000)
    ledger.place_order("OLD", "BUY", 40, 100, stop_price=99)
    ledger.set_instrument_metadata("OLD", issuer="ACME")
    ledger.configure_concentration_limits(100, 10)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "max_position_percent": 50,
        "candidates": [{
            "symbol": "NEW", "issuer": "acme",
            "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100, "estimated_cost_bps": 5,
            "confidence": 0.9,
        }],
    })

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["persisted_issuer_controls"]["enabled"] is True
    assert body["allocations"][0]["effective_max_position_percent"] <= 2.0
    assert body["allocations"][0]["notional"] <= 1_000
    assert body["allocations"][0]["decision"] == "PAPER_SIZING_CANDIDATE"
    assert body["orders_created"] == 0


def test_paper_risk_preview_requires_issuer_when_persisted_issuer_cap_active(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "issuer-required.sqlite3", starting_cash=50_000)
    ledger.configure_concentration_limits(100, 15)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "candidates": [{
            "symbol": "NEW", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    })

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "CANDIDATE_ISSUER_REQUIRED"


def test_paper_risk_preview_blocks_existing_issuer_breach(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "issuer-breach.sqlite3", starting_cash=50_000)
    ledger.place_order("OLD", "BUY", 100, 100, stop_price=90)
    ledger.set_instrument_metadata("OLD", issuer="ACME")
    ledger.configure_concentration_limits(100, 10)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "candidates": [{
            "symbol": "NEW", "issuer": "ACME",
            "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100,
        }],
    })

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "EXISTING_ISSUER_EXPOSURE_BREACH"


def test_paper_risk_preview_rejects_duplicate_candidate_issuers(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "issuer-duplicates.sqlite3", starting_cash=50_000)
    ledger.configure_concentration_limits(100, 20)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "candidates": [
            {"symbol": "AAA", "issuer": "ACME", "entry_price": 100, "stop_price": 95, "expected_edge_bps": 100},
            {"symbol": "BBB", "issuer": "acme", "entry_price": 100, "stop_price": 95, "expected_edge_bps": 90},
        ],
    })

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "DUPLICATE_CANDIDATE_ISSUER"


def test_paper_risk_preview_candidate_cap_can_only_tighten_request_cap(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "candidate-cap-preview.sqlite3", starting_cash=50_000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "max_position_percent": 20,
        "candidates": [{
            "symbol": "AAA", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100, "max_position_percent": 5,
        }],
    })

    assert response.status_code == 200, response.text
    assert response.json()["allocations"][0]["effective_max_position_percent"] == 5



def test_paper_risk_preview_applies_sector_and_issuer_caps_together(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "combined-concentration.sqlite3", starting_cash=50_000)
    ledger.place_order("OLD", "BUY", 40, 100, stop_price=99)
    ledger.set_instrument_metadata("OLD", sector="BANKS", issuer="ACME")
    ledger.configure_concentration_limits(20, 10)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "max_position_percent": 50,
        "candidates": [{
            "symbol": "NEW",
            "sector": "banks",
            "issuer": " acme ",
            "entry_price": 100,
            "stop_price": 95,
            "expected_edge_bps": 100,
            "estimated_cost_bps": 5,
            "confidence": 0.9,
        }],
    })

    assert response.status_code == 200, response.text
    body = response.json()
    allocation = body["allocations"][0]
    # Existing issuer exposure is 8% of approximately ₹50k, leaving 2%
    # (about ₹1,000) under the 10% issuer cap. The sector cap leaves more.
    assert body["persisted_sector_controls"]["sector_limit_enabled"] is True
    assert body["persisted_issuer_controls"]["enabled"] is True
    assert allocation["effective_max_position_percent"] <= 2.01
    assert allocation["notional"] <= 1_000
    assert allocation["decision"] == "PAPER_SIZING_CANDIDATE"
    assert body["preview_only"] is True
    assert body["orders_created"] == 0
    assert len(ledger.orders(100)) == 1


def test_paper_risk_preview_rejects_duplicate_candidate_symbols_even_without_issuer_caps(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "duplicate-symbol-preview.sqlite3", starting_cash=50_000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "max_position_percent": 20,
        "candidates": [
            {
                "symbol": "ACME",
                "entry_price": 100,
                "stop_price": 95,
                "expected_edge_bps": 100,
            },
            {
                "symbol": " acme ",
                "entry_price": 100,
                "stop_price": 90,
                "expected_edge_bps": 90,
            },
        ],
    })

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "DUPLICATE_CANDIDATE_SYMBOL"
    assert response.json()["detail"]["symbols"] == ["ACME"]
    assert ledger.orders(100) == []


def test_paper_risk_preview_rejects_candidate_when_observed_spread_exceeds_limit(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "spread-gate.sqlite3", starting_cash=10_000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "candidates": [{
            "symbol": "WIDE", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 200, "estimated_cost_bps": 10,
            "observed_spread_bps": 35, "max_spread_bps": 20,
        }],
    })
    assert response.status_code == 200, response.text
    allocation = response.json()["allocations"][0]
    assert allocation["decision"] == "NO_TRADE"
    assert allocation["reason"] == "SPREAD_EXCEEDS_LIMIT"
    assert allocation["observed_spread_bps"] == 35
    assert allocation["max_spread_bps"] == 20
    assert allocation["units"] == 0
    assert response.json()["orders_created"] == 0


def test_paper_risk_preview_rejects_incomplete_spread_gate_pair(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "_paper_ledger", PaperTradingLedger(tmp_path / "spread-pair.sqlite3", 10_000))
    response = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "candidates": [{
            "symbol": "BAD", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100, "observed_spread_bps": 10,
        }],
    })
    assert response.status_code == 422


def test_paper_risk_preview_can_require_candidate_observation_timestamps(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "strict-freshness-preview.sqlite3", 10_000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    base = {
        "portfolio_risk_percent": 1,
        "require_freshness_metadata": True,
        "candidates": [{
            "symbol": "FRESH", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100, "estimated_cost_bps": 5,
        }],
    }

    missing = client.post("/api/v1/paper-trading/risk-budget/preview", json=base)
    assert missing.status_code == 422
    assert "observed_at is required" in missing.text

    stale = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        **base,
        "candidates": [{
            **base["candidates"][0],
            "observed_at": "2026-12-18T00:00:00+00:00",
            "max_data_age_seconds": 60,
        }],
    })
    assert stale.status_code == 200, stale.text
    assert stale.json()["allocations"][0]["decision"] == "NO_TRADE"
    assert stale.json()["allocations"][0]["reason"] == "MARKET_DATA_STALE_OR_MISSING"
    assert stale.json()["orders_created"] == 0

    fresh = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        **base,
        "candidates": [{
            **base["candidates"][0],
            "observed_at": __import__("datetime").datetime.now(
                __import__("datetime").timezone.utc
            ).isoformat(),
            "max_data_age_seconds": 60,
        }],
    })
    assert fresh.status_code == 200, fresh.text
    assert fresh.json()["allocations"][0]["decision"] == "PAPER_SIZING_CANDIDATE"
    assert fresh.json()["orders_created"] == 0


def test_paper_risk_preview_rejects_invalid_freshness_policy_and_timestamp(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "_paper_ledger", PaperTradingLedger(tmp_path / "bad-freshness.sqlite3", 10_000))
    invalid_policy = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "require_freshness_metadata": 1,
        "candidates": [{"symbol": "ABC", "entry_price": 100, "stop_price": 95, "expected_edge_bps": 100}],
    })
    invalid_timestamp = client.post("/api/v1/paper-trading/risk-budget/preview", json={
        "portfolio_risk_percent": 1,
        "require_freshness_metadata": True,
        "candidates": [{
            "symbol": "ABC", "entry_price": 100, "stop_price": 95,
            "expected_edge_bps": 100, "observed_at": "2026-12-19T12:00:00",
        }],
    })
    assert invalid_policy.status_code == 422
    assert invalid_timestamp.status_code == 422
