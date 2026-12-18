from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_budget_api_returns_breakdown_and_cashflow_guidance():
    response = client.post("/api/v1/finance/budget", json={
        "monthly_income": 50000,
        "monthly_savings_goal": 10000,
        "monthly_expenses": {
            "housing": 16000,
            "utilities": 2000,
            "groceries": 8000,
            "transport": 3000,
            "healthcare": 1000,
            "insurance": 2000,
            "debt_payments": 5000,
            "education": 1000,
            "entertainment": 3000,
            "subscriptions": 1000,
            "other": 500,
        },
    })
    assert response.status_code == 200
    body = response.json()
    result = body["result"]
    assert body["status"] == "ANALYZED"
    assert result["monthly_surplus"] == 7500
    assert result["savings_rate_percent"] == 15
    assert result["savings_goal_gap"] == 2500
    assert result["categories"][0]["key"] == "housing"
    assert result["recommendations"]
    assert "user_supplied" in result["xai"]["input_source"]


def test_budget_api_rejects_negative_or_nonfinite_values():
    negative = client.post("/api/v1/finance/budget", json={
        "monthly_income": 10000,
        "monthly_expenses": {"groceries": -5},
    })
    nonfinite = client.post("/api/v1/finance/budget", json={
        "monthly_income": "NaN",
        "monthly_expenses": {},
    })
    assert negative.status_code == 422
    assert nonfinite.status_code == 422
    unknown_category = client.post("/api/v1/finance/budget", json={
        "monthly_income": 10000,
        "monthly_expenses": {"unrecognized": 250},
    })
    assert unknown_category.status_code == 422
