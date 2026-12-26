from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.trading_intelligence_api import router


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("FINAI_PAPER_DB", str(tmp_path / "alerts.sqlite3"))
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _create(client, **overrides):
    payload = {
        "symbol": "NIFTY",
        "condition": "AT_OR_ABOVE",
        "threshold": 25000,
        "label": "Breakout watch",
    }
    payload.update(overrides)
    response = client.post("/api/v1/trading-intelligence/alerts", json=payload)
    assert response.status_code == 200, response.text
    return response.json()["alert"]


def _mark(client, price, observed_at, **overrides):
    payload = {
        "symbol": "NIFTY",
        "price": price,
        "observed_at": observed_at,
        "source": "user_provided",
    }
    payload.update(overrides)
    return client.post("/api/v1/trading-intelligence/alerts/evaluate", json=payload)


def test_alert_initial_mark_and_threshold_crossing_are_persisted(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    alert = _create(client)
    below = _mark(client, 24990, "2026-12-02T09:15:00+05:30")
    assert below.status_code == 200
    assert below.json()["evaluated_count"] == 1
    assert below.json()["triggered_count"] == 0

    crossed = _mark(client, 25000, "2026-12-02T09:16:00+05:30")
    assert crossed.status_code == 200
    result = crossed.json()
    assert result["triggered_count"] == 1
    assert result["triggered"][0]["alert_id"] == alert["alert_id"]
    assert result["triggered"][0]["trigger_reason"] == "THRESHOLD_CROSSED"
    assert result["source"] == "USER_PROVIDED"

    repeated = _mark(client, 25020, "2026-12-02T09:17:00+05:30")
    assert repeated.status_code == 200
    assert repeated.json()["evaluated_count"] == 0
    listed = client.get("/api/v1/trading-intelligence/alerts").json()
    assert listed["alerts"][0]["status"] == "TRIGGERED"
    assert len(listed["events"]) == 1
    assert listed["live_market_data"] is False


def test_rearm_requires_condition_reset_before_a_second_trigger(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    alert = _create(client)
    first = _mark(client, 25010, "2026-12-02T09:15:00+05:30")
    assert first.status_code == 200
    assert first.json()["triggered"][0]["trigger_reason"] == "INITIAL_MARK_ALREADY_MET"

    rearmed = client.post(f"/api/v1/trading-intelligence/alerts/{alert['alert_id']}/rearm")
    assert rearmed.status_code == 200
    assert rearmed.json()["alert"]["status"] == "ACTIVE"

    still_above = _mark(client, 25020, "2026-12-02T09:16:00+05:30")
    assert still_above.status_code == 200
    assert still_above.json()["triggered_count"] == 0
    reset = _mark(client, 24980, "2026-12-02T09:17:00+05:30")
    assert reset.status_code == 200
    crossed_again = _mark(client, 25005, "2026-12-02T09:18:00+05:30")
    assert crossed_again.status_code == 200
    assert crossed_again.json()["triggered_count"] == 1
    assert len(client.get("/api/v1/trading-intelligence/alerts").json()["events"]) == 2


def test_below_alert_cancel_and_missing_alert_statuses(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    alert = _create(client, symbol="USDINR", condition="AT_OR_BELOW", threshold=84.5)
    result = _mark(client, 84.5, "2026-12-02T09:15:00+05:30", symbol="USDINR", source="synthetic_demo")
    assert result.status_code == 200
    assert result.json()["triggered_count"] == 1
    cancelled = client.post(f"/api/v1/trading-intelligence/alerts/{alert['alert_id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["alert"]["status"] == "CANCELLED"
    assert client.post(f"/api/v1/trading-intelligence/alerts/{alert['alert_id']}/rearm").status_code == 409
    assert client.post("/api/v1/trading-intelligence/alerts/9999/cancel").status_code == 404


def test_alert_marks_are_timezone_aware_monotonic_and_batch_atomic(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    _create(client)
    naive = _mark(client, 24900, "2026-12-02T09:15:00")
    assert naive.status_code == 422

    first = _mark(client, 24900, "2026-12-02T09:15:00+05:30")
    assert first.status_code == 200
    stale = _mark(client, 25010, "2026-12-02T09:14:59+05:30")
    assert stale.status_code == 409
    listed = client.get("/api/v1/trading-intelligence/alerts").json()
    assert float(listed["alerts"][0]["last_price"]) == 24900
    assert listed["alerts"][0]["status"] == "ACTIVE"


def test_alert_request_rejects_unknown_fields_and_invalid_symbols(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    extra = client.post("/api/v1/trading-intelligence/alerts", json={
        "symbol": "NIFTY", "condition": "AT_OR_ABOVE", "threshold": 25000, "provider_key": "no",
    })
    assert extra.status_code == 422
    invalid = client.post("/api/v1/trading-intelligence/alerts", json={
        "symbol": "NIFTY*!", "condition": "AT_OR_ABOVE", "threshold": 25000,
    })
    assert invalid.status_code == 422
    assert client.post("/api/v1/trading-intelligence/alerts", json={
        "symbol": "NIFTY", "condition": "CROSS", "threshold": 25000,
    }).status_code == 422
    assert client.post("/api/v1/trading-intelligence/alerts/evaluate", json={
        "symbol": "NIFTY", "price": 25000, "observed_at": "2026-12-02T09:15:00+05:30",
        "source": "paper_fill",
    }).status_code == 422


def test_alert_store_limits_active_rules_and_preserves_cancelled_history(tmp_path):
    from trading_intelligence.alerts import TradingAlertConflictError, TradingAlertStore

    store = TradingAlertStore(tmp_path / "store.sqlite3")
    for index in range(100):
        store.create({"symbol": f"S{index}", "condition": "AT_OR_ABOVE", "threshold": 1})
    try:
        store.create({"symbol": "OVER", "condition": "AT_OR_ABOVE", "threshold": 1})
    except TradingAlertConflictError:
        pass
    else:
        raise AssertionError("Expected the active alert cap to reject the 101st rule.")
    cancelled = store.cancel(1)
    assert cancelled["status"] == "CANCELLED"
    assert len(store.list_alerts(200)) == 100



def test_legacy_event_source_constraint_migrates_and_preserves_history(tmp_path):
    import sqlite3
    from trading_intelligence.alerts import TradingAlertStore

    db_path = tmp_path / "legacy-alert-events.sqlite3"
    store = TradingAlertStore(db_path)
    store.create({"symbol": "NIFTY", "condition": "AT_OR_ABOVE", "threshold": 100})
    first = store.evaluate_mark({
        "symbol": "NIFTY", "price": 100,
        "observed_at": "2026-12-02T09:15:00+05:30", "source": "user_provided",
    })
    assert first["triggered_count"] == 1

    # Recreate the previous CHECK constraint to model an existing user's DB.
    with sqlite3.connect(db_path) as con:
        con.execute("ALTER TABLE trading_alert_events RENAME TO trading_alert_events_legacy")
        con.execute(
            """CREATE TABLE trading_alert_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_id INTEGER NOT NULL REFERENCES trading_alerts(alert_id),
                symbol TEXT NOT NULL,
                condition TEXT NOT NULL,
                threshold TEXT NOT NULL,
                price TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                source TEXT NOT NULL CHECK (source IN ('user_provided', 'synthetic_demo')),
                trigger_reason TEXT NOT NULL
            )"""
        )
        con.execute(
            """INSERT INTO trading_alert_events
               SELECT event_id, alert_id, symbol, condition, threshold, price, observed_at, source, trigger_reason
               FROM trading_alert_events_legacy"""
        )
        con.execute("DROP TABLE trading_alert_events_legacy")

    migrated = TradingAlertStore(db_path)
    migrated.create({"symbol": "BANKNIFTY", "condition": "AT_OR_ABOVE", "threshold": 50000})
    paper_fill = migrated.evaluate_mark({
        "symbol": "BANKNIFTY", "price": 50000,
        "observed_at": "2026-12-02T09:16:00+05:30", "source": "paper_fill",
    })
    assert paper_fill["triggered_count"] == 1
    events = migrated.list_events(10)
    assert len(events) == 2
    assert {event["source"] for event in events} == {"user_provided", "paper_fill"}
