from fastapi.testclient import TestClient

from app.main import app


def test_model_recommendation_api_explains_keyless_default():
    response = TestClient(app).get("/api/v1/models/recommendation", params={"task": "risk"})
    assert response.status_code == 200
    body = response.json()
    assert body["profile"] == "recommended"
    assert body["selected_engine"] == "deterministic_risk_budget"
    assert body["weights_downloaded_to_client"] is False


def test_model_recommendation_api_marks_missing_provider_degraded():
    response = TestClient(app).get("/api/v1/models/recommendation", params={"task": "sentiment"})
    assert response.status_code == 200
    assert response.json()["status"] == "DEGRADED_NO_PROVIDER"


def test_model_recommendation_api_rejects_unknown_task():
    response = TestClient(app).get("/api/v1/models/recommendation", params={"task": "magic"})
    assert response.status_code == 422
