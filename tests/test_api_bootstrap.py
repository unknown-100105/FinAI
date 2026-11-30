"""Keyless API smoke and contract tests for the local FinAI demo."""
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_and_root_are_available():
    assert client.get("/health").json()["status"] == "ok"
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["name"] == "FinAI"


def test_expected_api_routes_are_registered():
    paths = {route.path for route in app.routes}
    expected = {
        "/api/v1/chat",
        "/api/v1/finance/emi",
        "/api/v1/finance/budget",
        "/api/v1/finance/sip",
        "/api/v1/finance/compound-interest",
        "/api/v1/portfolio/analyze",
        "/api/v1/paper-trading/portfolio",
        "/api/v1/paper-trading/orders",
        "/api/v1/paper-trading/reset",
        "/api/v1/resources",
        "/api/v1/compliance/catalog",
        "/api/v1/models",
        "/api/v1/market/analyst",
        "/api/v1/market/analyst/explain",
        "/api/v1/crypto/ohlcv",
        "/api/v1/crypto/arbitrage/scan-all",
        "/api/v1/crypto/mining/btc",
        "/api/v1/knowledge/investment-routes",
        "/api/v1/system/status",
    }
    assert expected <= paths


def test_resource_and_compliance_catalogs_are_populated():
    resources = client.get("/api/v1/resources").json()
    compliance = client.get("/api/v1/compliance/catalog").json()
    assert resources["count"] > 0
    assert compliance["items"]
    assert all(item["url"].startswith("https://") for item in compliance["items"])


def test_emi_calculation_is_deterministic():
    response = client.post("/api/v1/finance/emi", json={
        "principal": 1_000_000, "annual_rate": 8.5, "tenure_months": 240,
    })
    assert response.status_code == 200
    assert response.json()["result"]["monthly_emi"] == 8678.23


def test_invalid_finance_inputs_are_rejected():
    assert client.post("/api/v1/finance/emi", json={
        "principal": 0, "annual_rate": 8.5, "tenure_months": 240,
    }).status_code == 422
    assert client.post("/api/v1/finance/sip", json={
        "monthly_investment": 1000, "annual_return": -1, "years": 5,
    }).status_code == 422


def test_sip_projection_and_compound_interest():
    sip = client.post("/api/v1/finance/sip", json={
        "monthly_investment": 10_000, "annual_return": 12, "years": 10,
    }).json()["result"]
    assert sip["total_invested"] == 1_200_000
    assert round(sip["estimated_value"], 2) == 2_300_386.89

    compound = client.post("/api/v1/finance/compound-interest", json={
        "principal": 100_000, "annual_rate": 8, "years": 5, "compounding_frequency": 12,
    }).json()["result"]
    assert round(compound["final_amount"], 2) == 148_984.57


def test_portfolio_analysis_returns_provenance_and_metrics():
    response = client.post("/api/v1/portfolio/analyze", json={
        "assets": [
            {"name": "A", "quantity": 10, "current_price": 100, "cost_basis": 800},
            {"name": "B", "quantity": 5, "current_price": 200, "cost_basis": 900},
        ],
        "periodic_returns": [0.01, -0.005, 0.02, -0.01],
        "risk_free_rate_annual": 0.04,
    })
    assert response.status_code == 200
    body = response.json()
    assert body["valuation"]["total_market_value"] == 2000
    assert body["concentration"]["largest_position_percent"] == 50
    assert body["historical_risk"]["source"] == "user_supplied_return_series"
    assert body["xai"]["valuation_source"] == "user_supplied_holdings"


def test_offline_chat_calculators_and_safe_fallback():
    emi = client.post("/api/v1/chat", json={"text": "EMI for ₹10 lakh at 8.5% for 20 years"}).json()
    assert emi["intent"] == "EMI_QUERY"
    assert emi["result"]["monthly_emi"] == 8678.23

    sip = client.post("/api/v1/chat", json={"text": "SIP 5000 at 12% for 10 years"}).json()
    assert sip["intent"] == "SIP_QUERY"
    assert sip["status"] == "CALCULATED"

    education = client.post("/api/v1/chat", json={"text": "Explain diversification"}).json()
    assert education["status"] == "OFFLINE_ANSWER"
    assert "Diversification" in education["response"]

    fallback = client.post("/api/v1/chat", json={"text": "Hello FinAI"}).json()
    assert fallback["status"] == "OFFLINE_FALLBACK"


def test_market_and_crypto_endpoints_never_fabricate_live_data():
    for path in [
        "/api/v1/market/analyst",
        "/api/v1/market/analyst/explain",
        "/api/v1/crypto/ohlcv",
        "/api/v1/crypto/arbitrage/scan-all",
        "/api/v1/crypto/mining/btc",
    ]:
        body = client.get(path).json()
        assert body["status"] == "PROVIDER_UNCONFIGURED"
