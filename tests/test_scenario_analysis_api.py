from fastapi.testclient import TestClient

from app.main import app
from trading_intelligence.scenario_analysis import run_factor_scenarios

client = TestClient(app)


def test_factor_shocks_net_hedge_contributions():
    result = run_factor_scenarios(
        [
            {"symbol": "LONG", "market_value": 1000, "factor_betas": {"RATE": 1}},
            {"symbol": "HEDGE", "market_value": -500, "factor_betas": {"RATE": 1}},
        ],
        [{"name": "rates up", "shocks": {"RATE": 0.1}}],
    )
    scenario = result["scenarios"][0]
    assert scenario["estimated_pnl"] == 50.0
    assert [row["estimated_pnl"] for row in scenario["position_contributions"]] == [100.0, -50.0]


def test_factor_shock_api_returns_explicit_research_boundary():
    response = client.post(
        "/api/v1/trading-intelligence/scenarios/factor-shocks",
        json={
            "positions": [{"symbol": "ABC", "market_value": 1000, "factor_betas": {"INDEX": 1.2}}],
            "scenarios": [{"name": "market selloff", "shocks": {"INDEX": -0.1}}],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "SCENARIO_RESEARCH_ONLY"
    assert body["scenarios"][0]["estimated_pnl"] == -120.0
    assert body["limitations"]


def test_factor_shock_api_rejects_unknown_factor_and_extra_fields():
    base = {
        "positions": [{"symbol": "ABC", "market_value": 1000, "factor_betas": {"INDEX": 1}}],
        "scenarios": [{"name": "unknown", "shocks": {"RATES": 0.1}}],
    }
    assert client.post("/api/v1/trading-intelligence/scenarios/factor-shocks", json=base).status_code == 422
    base["unexpected"] = True
    assert client.post("/api/v1/trading-intelligence/scenarios/factor-shocks", json=base).status_code == 422
