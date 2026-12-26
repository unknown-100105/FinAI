import pytest

from fastapi.testclient import TestClient
from app import main
from paper_trading.ledger import LedgerError, PaperTradingLedger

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


def test_api_order_idempotency_and_conflict(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "api-idempotency.sqlite3", 50000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    payload = {"symbol": "NIFTYETF", "side": "BUY", "quantity": 2, "price": 100, "client_order_id": "api-retry-01"}
    first = client.post("/api/v1/paper-trading/orders", json=payload)
    duplicate = client.post("/api/v1/paper-trading/orders", json=payload)
    assert first.status_code == 200
    assert duplicate.status_code == 200
    assert duplicate.json()["order"]["idempotency_replayed"] is True
    assert duplicate.json()["order"]["order_id"] == first.json()["order"]["order_id"]
    assert duplicate.json()["portfolio"] == first.json()["portfolio"]
    assert len(ledger.orders(200)) == 1
    conflict = client.post("/api/v1/paper-trading/orders", json={**payload, "quantity": 3})
    assert conflict.status_code == 409


def test_api_order_idempotency_conflicts_when_classification_changes(tmp_path, monkeypatch):
    ledger = PaperTradingLedger(tmp_path / "api-classification-idempotency.sqlite3", 50000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    payload = {
        "symbol": "NIFTYETF", "side": "BUY", "quantity": 2, "price": 100,
        "client_order_id": "api-classification-01",
        "sector": "Technology", "issuer": "Example Holdings",
    }

    first = client.post("/api/v1/paper-trading/orders", json=payload)
    replay = client.post("/api/v1/paper-trading/orders", json=payload)
    changed_issuer = client.post(
        "/api/v1/paper-trading/orders",
        json={**payload, "issuer": "Different Issuer"},
    )
    changed_sector = client.post(
        "/api/v1/paper-trading/orders",
        json={**payload, "sector": "Healthcare"},
    )

    assert first.status_code == 200, first.text
    assert replay.status_code == 200, replay.text
    assert replay.json()["order"]["idempotency_replayed"] is True
    assert changed_issuer.status_code == 409
    assert changed_sector.status_code == 409
    assert len(ledger.orders(200)) == 1
    assert ledger.portfolio()["positions"][0]["symbol"] == "NIFTYETF"


def test_api_rejects_invalid_client_order_id(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "_paper_ledger", PaperTradingLedger(tmp_path / "invalid-id-api.sqlite3", 1000))
    response = client.post("/api/v1/paper-trading/orders", json={"symbol": "ABC", "side": "BUY", "quantity": 1, "price": 10, "client_order_id": "bad id"})
    assert response.status_code == 422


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



def test_new_paper_fill_evaluates_matching_alert_once_and_ignores_idempotent_replay(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    db_path = tmp_path / "paper-fill-alerts.sqlite3"
    monkeypatch.setenv("FINAI_PAPER_DB", str(db_path))
    monkeypatch.setattr(main, "_paper_ledger", PaperTradingLedger(db_path, 50000))

    created = client.post("/api/v1/trading-intelligence/alerts", json={
        "symbol": "NIFTY", "condition": "AT_OR_ABOVE", "threshold": 100, "label": "Paper fill integration",
    })
    assert created.status_code == 200, created.text

    baseline_time = (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()
    baseline = client.post("/api/v1/trading-intelligence/alerts/evaluate", json={
        "symbol": "NIFTY", "price": 99, "observed_at": baseline_time, "source": "user_provided",
    })
    assert baseline.status_code == 200
    assert baseline.json()["triggered_count"] == 0

    payload = {
        "symbol": "NIFTY", "side": "BUY", "quantity": 1, "price": 100,
        "client_order_id": "paper-alert-fill-001",
    }
    filled = client.post("/api/v1/paper-trading/orders", json=payload)
    assert filled.status_code == 200, filled.text
    body = filled.json()
    assert body["order"]["idempotency_replayed"] is False
    assert body["alert_evaluation"]["status"] == "EVALUATED"
    assert body["alert_evaluation"]["source"] == "PAPER_FILL"
    assert body["alert_evaluation"]["triggered_count"] == 1
    assert body["alert_evaluation"]["triggered"][0]["source"] == "paper_fill"

    replay = client.post("/api/v1/paper-trading/orders", json=payload)
    assert replay.status_code == 200, replay.text
    assert replay.json()["order"]["idempotency_replayed"] is True
    assert replay.json()["alert_evaluation"]["status"] == "SKIPPED_IDEMPOTENT_REPLAY"
    events = client.get("/api/v1/trading-intelligence/alerts").json()["events"]
    assert len(events) == 1
    assert events[0]["source"] == "paper_fill"



def test_paper_mark_to_market_evaluates_matching_alerts_for_every_mark(tmp_path, monkeypatch):
    db_path = tmp_path / "paper-mark-alerts.sqlite3"
    monkeypatch.setenv("FINAI_PAPER_DB", str(db_path))
    ledger = PaperTradingLedger(db_path, 100000)
    ledger.place_order("NIFTY", "BUY", 1, 90)
    ledger.place_order("BANKNIFTY", "BUY", 1, 50)
    monkeypatch.setattr(main, "_paper_ledger", ledger)

    for symbol, threshold in (("NIFTY", 100), ("BANKNIFTY", 60)):
        created = client.post("/api/v1/trading-intelligence/alerts", json={
            "symbol": symbol, "condition": "AT_OR_ABOVE", "threshold": threshold,
        })
        assert created.status_code == 200, created.text

    response = client.post("/api/v1/paper-trading/mark-to-market", json={
        "prices": {"NIFTY": 101, "BANKNIFTY": 61},
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "MARKED"
    assert body["risk_controls"]["last_marked_at"]
    assert {item["symbol"] for item in body["alert_evaluations"]} == {"NIFTY", "BANKNIFTY"}
    assert all(item["status"] == "EVALUATED" and item["triggered_count"] == 1 for item in body["alert_evaluations"])
    events = client.get("/api/v1/trading-intelligence/alerts").json()["events"]
    assert len(events) == 2
    assert {event["source"] for event in events} == {"user_provided"}
    assert {event["observed_at"] for event in events} == {body["risk_controls"]["last_marked_at"]}


def test_legacy_mixed_case_metadata_is_aggregated_for_status_and_buy_gate(tmp_path):
    """Old databases must not bypass concentration caps via pre-normalized labels."""
    from paper_trading.ledger import LedgerError

    ledger = PaperTradingLedger(tmp_path / "legacy-concentration.sqlite3", 10000)
    ledger.place_order("AAA", "BUY", 10, 100)
    ledger.place_order("BBB", "BUY", 10, 100)

    # Simulate rows written by an older release before canonicalization on write.
    con = ledger._connect()
    try:
        con.execute(
            "INSERT INTO paper_instrument_metadata(symbol, sector, issuer, classification_source, updated_at) VALUES (?, ?, ?, 'USER_SUPPLIED', 'legacy')",
            ("AAA", "Technology", "Example Group"),
        )
        con.execute(
            "INSERT INTO paper_instrument_metadata(symbol, sector, issuer, classification_source, updated_at) VALUES (?, ?, ?, 'USER_SUPPLIED', 'legacy')",
            ("BBB", " technology ", "EXAMPLE GROUP"),
        )
        con.commit()
    finally:
        con.close()

    status = ledger.concentration_status()
    assert status["current_sector_exposure_percent"] == {"TECHNOLOGY": "20.00"}
    assert status["current_issuer_exposure_percent"] == {"EXAMPLE GROUP": "20.00"}

    ledger.configure_concentration_limits(15, 15)
    with pytest.raises(LedgerError, match="Projected sector exposure"):
        ledger.place_order("CCC", "BUY", 1, 100, sector="TECHNOLOGY", issuer="EXAMPLE GROUP")
    assert len(ledger.orders(100)) == 2


def test_suitability_gated_buy_is_checked_atomically_before_paper_fill(tmp_path, monkeypatch):
    from datetime import datetime, timezone

    ledger = PaperTradingLedger(tmp_path / "suitability-gated.sqlite3", 50000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    payload = {
        "symbol": "NIFTYETF", "side": "BUY", "quantity": 1, "price": 100,
        "client_order_id": "suitability-gate-001",
        "suitability": {
            "strategy_id": "swing", "observed_at": datetime.now(timezone.utc).isoformat(),
            "max_age_seconds": 60, "gross_edge_bps": 100, "fee_bps": 1,
            "slippage_bps": 1, "risk_required": 10, "risk_available": 20,
            "required_metadata": [], "available_metadata": [],
            "event_context_required": False, "event_context_available": False,
        },
    }
    accepted = client.post("/api/v1/paper-trading/orders/suitability-gated", json=payload)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["order"]["suitability_decision"]["recommendation"] == "TRADE_CANDIDATE"
    assert len(ledger.orders(20)) == 1
    replay = client.post("/api/v1/paper-trading/orders/suitability-gated", json=payload)
    assert replay.status_code == 200, replay.text
    assert replay.json()["order"]["idempotency_replayed"] is True
    assert len(ledger.orders(20)) == 1


def test_suitability_gated_buy_abstains_without_mutating_paper_ledger(tmp_path, monkeypatch):
    from datetime import datetime, timezone

    ledger = PaperTradingLedger(tmp_path / "suitability-abstain.sqlite3", 50000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    payload = {
        "symbol": "NIFTYETF", "side": "BUY", "quantity": 1, "price": 100,
        "client_order_id": "suitability-gate-no-trade",
        "suitability": {
            "strategy_id": "breakout", "observed_at": datetime.now(timezone.utc).isoformat(),
            "max_age_seconds": 60, "gross_edge_bps": 1, "fee_bps": 2,
            "slippage_bps": 0, "risk_required": 10, "risk_available": 20,
            "required_metadata": [], "available_metadata": [],
            "event_context_required": False, "event_context_available": False,
        },
    }
    before = ledger.portfolio()
    response = client.post("/api/v1/paper-trading/orders/suitability-gated", json=payload)
    assert response.status_code == 400
    assert "COSTS_OVERWHELM_GROSS_EDGE" in response.json()["detail"]
    assert ledger.portfolio() == before
    assert ledger.orders(20) == []


def test_suitability_gated_buy_rechecks_required_event_freshness_inside_ledger(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    ledger = PaperTradingLedger(tmp_path / "suitability-event-freshness.sqlite3", 50000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    now = datetime.now(timezone.utc)
    base = {
        "symbol": "NIFTYETF", "side": "BUY", "quantity": 1, "price": 100,
        "suitability": {
            "strategy_id": "event-driven", "observed_at": now.isoformat(),
            "max_age_seconds": 60, "gross_edge_bps": 100, "fee_bps": 1,
            "slippage_bps": 1, "risk_required": 10, "risk_available": 20,
            "required_metadata": [], "available_metadata": [],
            "event_context_required": True, "event_context_available": True,
            "event_context_observed_at": (now - timedelta(seconds=120)).isoformat(),
            "max_event_context_age_seconds": 30,
        },
    }

    stale = client.post(
        "/api/v1/paper-trading/orders/suitability-gated",
        json={**base, "client_order_id": "event-stale-001"},
    )
    assert stale.status_code == 400
    assert "REQUIRED_EVENT_CONTEXT_UNAVAILABLE" in stale.json()["detail"]
    assert ledger.orders(20) == []
    assert ledger.portfolio()["positions"] == []

    fresh_evidence = {
        **base["suitability"],
        "event_context_observed_at": (datetime.now(timezone.utc) - timedelta(seconds=2)).isoformat(),
        "max_event_context_age_seconds": 30,
    }
    accepted = client.post(
        "/api/v1/paper-trading/orders/suitability-gated",
        json={
            **base,
            "client_order_id": "event-fresh-001",
            "suitability": fresh_evidence,
        },
    )
    assert accepted.status_code == 200, accepted.text
    event = accepted.json()["order"]["suitability_decision"]["event_context_evidence"]
    assert event["fresh"] is True
    assert event["source_authenticated"] is False
    assert len(ledger.orders(20)) == 1


def test_suitability_gated_buy_rejects_kill_switch_and_non_buy(tmp_path, monkeypatch):
    from datetime import datetime, timezone

    ledger = PaperTradingLedger(tmp_path / "suitability-controls.sqlite3", 50000)
    monkeypatch.setattr(main, "_paper_ledger", ledger)
    evidence = {
        "strategy_id": "momentum", "observed_at": datetime.now(timezone.utc).isoformat(),
        "max_age_seconds": 60, "gross_edge_bps": 100, "fee_bps": 1,
        "slippage_bps": 1, "risk_required": 10, "risk_available": 20,
        "required_metadata": [], "available_metadata": [],
        "event_context_required": False, "event_context_available": False,
        "kill_switch_active": True,
    }
    payload = {
        "symbol": "NIFTYETF", "side": "BUY", "quantity": 1, "price": 100,
        "client_order_id": "suitability-kill-switch", "suitability": evidence,
    }
    rejected = client.post("/api/v1/paper-trading/orders/suitability-gated", json=payload)
    assert rejected.status_code == 400
    assert ledger.orders(20) == []
    wrong_side = client.post(
        "/api/v1/paper-trading/orders/suitability-gated",
        json={**payload, "side": "SELL", "client_order_id": "suitability-sell"},
    )
    assert wrong_side.status_code == 422
    assert ledger.orders(20) == []

def test_concurrent_suitability_gated_buys_share_one_atomic_stop_budget(tmp_path):
    """Two individually suitable BUYs cannot reserve the same stop-risk budget."""
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime, timezone

    db_path = tmp_path / "suitability-concurrent-stop-budget.sqlite3"
    first = PaperTradingLedger(db_path, 10000)
    second = PaperTradingLedger(db_path, 10000)
    first.configure_stop_risk_budget("4")
    # The paper ledger is paused by default; explicitly opt this test into
    # simulated order entry before exercising the aggregate risk race.
    first.set_trading_enabled(True)

    def submit(ledger, symbol, client_order_id):
        evidence = {
            "strategy_id": "swing_breakout",
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "max_age_seconds": 60,
            "gross_edge_bps": 100,
            "fee_bps": 1,
            "slippage_bps": 1,
            "risk_required": 1,
            "risk_available": 4,
            "required_metadata": [],
            "available_metadata": [],
            "event_context_required": False,
            "event_context_available": False,
        }
        try:
            result = ledger.place_order(
                symbol=symbol,
                side="BUY",
                quantity="1",
                price="100",
                stop_price="97",
                client_order_id=client_order_id,
                suitability=evidence,
            )
            return ("accepted", result)
        except LedgerError as exc:
            return ("rejected", str(exc))

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(submit, first, "ALPHA", "suitability-race-alpha"),
            pool.submit(submit, second, "BETA", "suitability-race-beta"),
        ]
        outcomes = [future.result(timeout=15) for future in futures]

    accepted = [value for status, value in outcomes if status == "accepted"]
    rejected = [value for status, value in outcomes if status == "rejected"]
    assert len(accepted) == 1
    assert len(rejected) == 1
    assert "stop-risk" in rejected[0].lower() or "stop risk" in rejected[0].lower()

    final = first.portfolio()
    assert len(final["positions"]) == 1
    assert len(first.orders(20)) == 1
    stop_risk = first.open_position_stop_risk()
    assert stop_risk["complete"] is True
    assert float(stop_risk["total_stop_risk"]) <= 4
