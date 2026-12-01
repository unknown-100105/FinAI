from fastapi.testclient import TestClient

from app.main import app


def test_route_registry_has_new_modules():
    paths = {route.path for route in app.routes}
    expected = {
        "/api/v1/compliance/catalog",
        "/api/v1/finance/budget",
        "/api/v1/resources",
        "/api/v1/models",
        "/api/v1/market/analyst",
        "/api/v1/market/analyst/explain",
        "/api/v1/crypto/ohlcv",
        "/api/v1/crypto/arbitrage/scan-all",
        "/api/v1/crypto/mining/btc",
        "/api/v1/knowledge/investment-routes",
        "/api/v1/knowledge/search",
        "/api/v1/system/status",
    }
    assert expected <= paths


def test_system_status_is_reachable():
    client = TestClient(app)
    response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "/api/v1/resources" in body["api_prefixes"]


def test_resource_catalog_is_reachable():
    client = TestClient(app)
    response = client.get("/api/v1/resources")
    assert response.status_code == 200
    assert response.json()["count"] > 0


def test_compliance_catalog_is_reachable():
    client = TestClient(app)
    response = client.get("/api/v1/compliance/catalog")
    assert response.status_code == 200
    assert response.json()["items"]


def test_portfolio_api_returns_historical_var_and_cvar_for_user_returns():
    client = TestClient(app)
    response = client.post("/api/v1/portfolio/analyze", json={
        "assets": [{"name": "ABC", "quantity": 10, "current_price": 100}],
        "periodic_returns": [0.01, -0.005, 0.008, -0.012, 0.006, 0.004],
        "risk_free_rate_annual": 0.06,
        "periods_per_year": 252,
    })
    assert response.status_code == 200
    risk = response.json()["historical_risk"]
    assert risk["historical_var_95_percent"] == 1.2
    assert risk["historical_cvar_95_percent"] == 1.2
    assert risk["historical_var_99_percent"] == 1.2
    assert risk["historical_cvar_99_percent"] == 1.2
    assert risk["sample_warning"]


def test_model_registry_endpoint_is_reachable():
    client = TestClient(app)
    response = client.get("/api/v1/models?capability=financial_qa")
    assert response.status_code == 200
    assert "models" in response.json()
