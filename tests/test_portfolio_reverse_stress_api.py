"""Feature-flagged reverse-stress API integration contract tests."""
import os
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def payload():
    return {
        "scenario_name": "30 percent loss",
        "target_loss_percent": 30,
        "assets": [
            {"name": "Equity", "quantity": 10, "current_price": 100, "sector": "Technology", "asset_class": "Equity"},
            {"name": "Debt", "quantity": 5, "current_price": 200, "sector": "Fixed income", "asset_class": "Debt"},
        ],
        "sector_shocks": {"Technology": -10},
        "holding_shocks": {"Equity": -5},
    }


def test_reverse_stress_api_is_disabled_by_default_flag():
    with patch.dict(os.environ, {"FINAI_ENABLE_REVERSE_STRESS": "0"}):
        response = client.post("/api/v1/portfolio/reverse-stress-test", json=payload())
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "FEATURE_DISABLED"


def test_reverse_stress_api_returns_explainable_solution_when_enabled():
    with patch.dict(os.environ, {"FINAI_ENABLE_REVERSE_STRESS": "1"}):
        response = client.post("/api/v1/portfolio/reverse-stress-test", json=payload())
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "SOLVED"
    assert body["target_loss_percent"] == 30
    assert body["required_market_shock_percent"] == -22.5
    assert body["achieved_loss_percent"] == 30
    assert body["xai"]["method"].startswith("bounded bisection")
    assert body["disclaimer"]


def test_reverse_stress_api_rejects_unreachable_target():
    request = payload()
    request["target_loss_percent"] = 100
    request["sector_shocks"] = {"Technology": 20}
    with patch.dict(os.environ, {"FINAI_ENABLE_REVERSE_STRESS": "true"}):
        response = client.post("/api/v1/portfolio/reverse-stress-test", json=request)
    assert response.status_code == 422
    assert "unreachable" in response.json()["detail"]


def test_reverse_stress_api_rejects_invalid_bounds_and_extra_fields():
    request = payload()
    request["market_shock_bounds"] = [-150, 50]
    with patch.dict(os.environ, {"FINAI_ENABLE_REVERSE_STRESS": "1"}):
        response = client.post("/api/v1/portfolio/reverse-stress-test", json=request)
    assert response.status_code == 422
    request = payload()
    request["unexpected"] = "not accepted"
    with patch.dict(os.environ, {"FINAI_ENABLE_REVERSE_STRESS": "1"}):
        response = client.post("/api/v1/portfolio/reverse-stress-test", json=request)
    assert response.status_code == 422


def test_reverse_stress_capability_is_advertised_only_when_enabled():
    with patch.dict(os.environ, {"FINAI_ENABLE_REVERSE_STRESS": "0"}):
        features = client.get("/api/v1/system/capabilities").json()["research_features"]
    assert "reverse_stress" not in features

    with patch.dict(os.environ, {"FINAI_ENABLE_REVERSE_STRESS": "1"}):
        features = client.get("/api/v1/system/capabilities").json()["research_features"]
    assert "reverse_stress" in features


def test_reverse_stress_capability_uses_documented_truthy_values():
    with patch.dict(os.environ, {"FINAI_ENABLE_REVERSE_STRESS": "yes"}):
        features = client.get("/api/v1/system/capabilities").json()["research_features"]
    assert "reverse_stress" in features

    with patch.dict(os.environ, {"FINAI_ENABLE_REVERSE_STRESS": "on"}):
        features = client.get("/api/v1/system/capabilities").json()["research_features"]
    assert "reverse_stress" not in features
