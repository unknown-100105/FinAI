from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_finance_and_portfolio_endpoints_reject_nonfinite_inputs():
    invalid_payloads = [
        ("/api/v1/finance/emi", {
            "principal": "Infinity", "annual_rate": 8.5, "tenure_months": 120,
        }),
        ("/api/v1/finance/sip", {
            "monthly_investment": 5000, "annual_return": "NaN", "years": 10,
        }),
        ("/api/v1/finance/compound-interest", {
            "principal": 10000, "annual_rate": "Infinity", "years": 5,
        }),
        ("/api/v1/portfolio/analyze", {
            "assets": [{"name": "A", "quantity": 1, "current_price": "NaN"}],
        }),
        ("/api/v1/portfolio/analyze", {
            "assets": [{"name": "A", "quantity": 1, "current_price": 100}],
            "periodic_returns": [0.01, "Infinity"],
        }),
        ("/api/v1/portfolio/analyze", {
            "assets": [{"name": "A", "quantity": 1, "current_price": 100}],
            "risk_free_rate_annual": "NaN",
        }),
    ]
    for path, payload in invalid_payloads:
        response = client.post(path, json=payload)
        assert response.status_code == 422, (path, payload, response.text)
