from fastapi.testclient import TestClient
from app import main

client = TestClient(main.app)

def _payload():
    return {
        "symbol": "ACMEIPO", "exchange": "NSE",
        "offer_price_low": 90, "offer_price_high": 100,
        "issue_size_crore": 1200, "fresh_issue_percent": 60,
        "revenue_growth_percent": 18, "ebitda_margin_percent": 12,
        "debt_to_equity": 0.8, "promoter_lockup_days": 365,
        "use_of_proceeds_disclosed": True,
        "audited_financials_available": True,
        "risk_factors_disclosed": True,
    }

def test_ipo_diligence_returns_disclosure_coverage_not_a_trade_signal():
    response = client.post("/api/v1/trading-intelligence/ipo/diligence", json=_payload())
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "REVIEW_READY"
    assert body["disclosure_coverage_percent"] == 100
    assert body["trading_decision"] == "NO_TRADE"
    assert body["source_status"] == "USER_SUPPLIED_UNVERIFIED"
    assert body["live_market_data"] is False and body["broker_execution"] is False

def test_ipo_diligence_reports_missing_fields_and_risk_flags():
    payload = _payload()
    payload.pop("audited_financials_available")
    payload["revenue_growth_percent"] = -5
    payload["debt_to_equity"] = 3
    response = client.post("/api/v1/trading-intelligence/ipo/diligence", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "INSUFFICIENT_DATA"
    assert "audited_financials_available" in body["missing_fields"]
    assert {flag["code"] for flag in body["risk_flags"]} >= {"NEGATIVE_REVENUE_GROWTH", "HIGH_DEBT_TO_EQUITY"}

def test_ipo_diligence_rejects_invalid_offer_range_and_unknown_fields():
    payload = _payload()
    payload["offer_price_low"] = 110
    assert client.post("/api/v1/trading-intelligence/ipo/diligence", json=payload).status_code == 422
    payload = _payload()
    payload["guaranteed_listing_gain"] = True
    assert client.post("/api/v1/trading-intelligence/ipo/diligence", json=payload).status_code == 422

def test_ipo_diligence_rejects_boolean_numeric_fields():
    payload = _payload()
    payload["issue_size_crore"] = True
    response = client.post("/api/v1/trading-intelligence/ipo/diligence", json=payload)
    assert response.status_code == 422
