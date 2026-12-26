from fastapi.testclient import TestClient

from app.main import app


def test_amio_route_api_exposes_deterministic_risk_route_without_provider_probe():
    response = TestClient(app).get(
        "/api/v1/models/amio/route",
        params={"task": "risk_sizing"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["orchestrator"] == "AMIO"
    assert body["selected_engine"] == "DETERMINISTIC_RULE_ENGINE"
    assert body["inference_performed"] is False
    assert body["provider_eligibility"]["status"] == "NO_ELIGIBLE_PROVIDER"
    assert body["live_trading_enabled"] is False


def test_amio_route_api_supports_recommended_alias_and_rejects_unknown_tasks():
    client = TestClient(app)
    response = client.get(
        "/api/v1/models/amio/route",
        params={"task": "multilingual_explanation", "profile": "RECOMMENDED"},
    )
    assert response.status_code == 200
    assert response.json()["profile_label"] == "Recommended / Best for Me"

    invalid = client.get(
        "/api/v1/models/amio/route",
        params={"task": "unknown_task"},
    )
    assert invalid.status_code == 422
