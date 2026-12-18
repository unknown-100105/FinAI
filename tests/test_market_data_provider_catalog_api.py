from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_market_data_provider_catalog_is_informational_and_does_not_claim_live_data():
    response = client.get("/api/v1/trading-intelligence/market-data/providers")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "INFORMATIONAL_ONLY"
    assert payload["providers_configured"] is False
    assert payload["live_market_data"] is False
    providers = {item["id"]: item for item in payload["providers"]}
    assert providers["marketdata_app"]["quota"] == "100 API credits/day"
    assert providers["marketdata_app"]["real_time_free"] is False
    assert providers["marketstack"]["quota"] == "100 requests/month"
    assert providers["alpha_vantage"]["quota"] == "25 requests/day for standard free usage"
    assert all(item["key_required"] for item in providers.values())
    assert all(item["official_url"].startswith("https://") for item in providers.values())


def test_market_data_provider_catalog_discloses_free_plan_licensing_boundaries():
    response = client.get("/api/v1/trading-intelligence/market-data/providers")
    providers = {item["id"]: item for item in response.json()["providers"]}

    assert providers["marketdata_app"]["licensing"]["free_plan_scope"] == "Personal non-professional use only"
    assert providers["marketdata_app"]["licensing"]["free_plan_scope"] != "Internal use"
    assert "prohibited" in providers["marketdata_app"]["licensing"]["redistribution"].lower()
    assert providers["marketstack"]["licensing"]["commercial_use"] == "Not shown as included on free plan"
    assert providers["alpha_vantage"]["licensing"]["commercial_use"] == "Personal non-commercial use by default; other use requires a written agreement"
    assert all(item["licensing"]["terms_url"].startswith("https://") for item in providers.values())


def test_market_data_provider_catalog_is_copy_safe_between_requests():
    first = client.get("/api/v1/trading-intelligence/market-data/providers").json()
    first["providers"][0]["limitations"].clear()
    first["providers"][0]["licensing"]["commercial_use"] = "MUTATED"
    first["selection_guidance"].clear()
    second = client.get("/api/v1/trading-intelligence/market-data/providers").json()
    assert second["providers"][0]["limitations"]
    assert second["providers"][0]["licensing"]["commercial_use"] != "MUTATED"
    assert second["selection_guidance"]


def test_market_data_free_plan_is_personal_only_and_not_redistributable():
    response = client.get("/api/v1/trading-intelligence/market-data/providers")
    provider = next(item for item in response.json()["providers"] if item["id"] == "marketdata_app")
    licensing = provider["licensing"]

    assert licensing["free_plan_scope"] == "Personal non-professional use only"
    assert "prohibited" in licensing["redistribution"].lower()
    assert "shared FinAI service" in licensing["adapter_policy"]
    assert licensing["terms_url"].endswith("data-redistribution/")
    assert licensing["account_terms_url"].endswith("/terms/")
    assert "delete on account closure" in licensing["data_retention"]
    assert "Single-IP" in licensing["single_ip_and_account_sharing"]
