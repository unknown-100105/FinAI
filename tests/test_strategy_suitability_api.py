from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
NOW = datetime.now(timezone.utc)


def payload(**changes):
    value = {
        "strategy_id": "swing_breakout",
        "observed_at": (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat(),
        "max_age_seconds": 60,
        "gross_edge_bps": 80,
        "fee_bps": 5,
        "slippage_bps": 10,
        "other_cost_bps": 5,
        "risk_required": 50,
        "risk_available": 100,
        "required_metadata": ["currency", "contract_multiplier"],
        "available_metadata": ["currency", "contract_multiplier"],
        "minimum_net_edge_bps": 10,
    }
    value.update(changes)
    return value


def test_suitability_api_returns_research_candidate_not_order_authorization():
    response = client.post("/api/v1/trading-intelligence/suitability/evaluate", json=payload())
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["recommendation"] == "TRADE_CANDIDATE"
    assert result["net_edge_bps"] == 60
    assert result["status"] == "RESEARCH_ONLY"
    assert result["live_market_data"] is False
    assert result["broker_execution"] is False


def test_suitability_api_abstains_when_costs_erase_edge():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(fee_bps=40, slippage_bps=40),
    )
    assert response.status_code == 200
    assert response.json()["recommendation"] == "NO_TRADE"
    assert "COSTS_OVERWHELM_GROSS_EDGE" in response.json()["reasons"]


def test_suitability_api_abstains_when_timestamp_is_missing_or_stale():
    missing = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(observed_at=None),
    )
    stale = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(observed_at=(NOW - timedelta(hours=1)).isoformat()),
    )
    assert missing.json()["recommendation"] == "NO_TRADE"
    assert "DATA_TIMESTAMP_MISSING" in missing.json()["reasons"]
    assert stale.json()["recommendation"] == "NO_TRADE"
    assert "DATA_STALE" in stale.json()["reasons"]


def test_suitability_api_abstains_on_missing_metadata_event_context_and_risk():
    response = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(
            available_metadata=["currency"],
            event_context_required=True,
            risk_required=101,
            risk_available=100,
        ),
    )
    reasons = response.json()["reasons"]
    assert response.json()["recommendation"] == "NO_TRADE"
    assert "REQUIRED_METADATA_MISSING:contract_multiplier" in reasons
    assert "REQUIRED_EVENT_CONTEXT_UNAVAILABLE" in reasons
    assert "RISK_BUDGET_EXCEEDED" in reasons


def test_suitability_api_rejects_unknown_fields_and_naive_timestamps():
    unknown = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(untrusted_override=True),
    )
    naive = client.post(
        "/api/v1/trading-intelligence/suitability/evaluate",
        json=payload(observed_at="2026-12-14T12:00:00"),
    )
    assert unknown.status_code == 422
    assert naive.status_code == 422
