import pytest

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
            "principal": "NaN", "annual_rate": 8, "years": 5,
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


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("/api/v1/finance/emi", {"principal": True, "annual_rate": 8.5, "tenure_months": 120}),
        ("/api/v1/finance/sip", {"monthly_investment": 5000, "annual_return": False, "years": 10}),
        ("/api/v1/finance/compound-interest", {"principal": 1000, "annual_rate": True, "years": 5}),
        ("/api/v1/portfolio/analyze", {"assets": [{"name": "A", "quantity": True, "current_price": 100}]}),
        ("/api/v1/portfolio/analyze", {"assets": [{"name": "A", "quantity": 1, "current_price": 100}], "risk_free_rate_annual": True}),
        ("/api/v1/paper-trading/orders", {"symbol": "BOOL", "side": "BUY", "quantity": True, "price": 100}),
    ],
)
def test_financial_numeric_fields_reject_json_booleans(path, payload):
    response = client.post(path, json=payload)
    assert response.status_code == 422, (path, payload, response.text)


def test_explicit_boolean_control_fields_remain_valid():
    from app.main import PaperControlRequest

    request = PaperControlRequest(enabled=False, confirm=True)
    assert request.enabled is False
    assert request.confirm is True


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("/api/v1/portfolio/analyze", {"assets": [{"name": "A", "quantity": 1, "current_price": 100}], "periodic_returns": [0.01, True]}),
        ("/api/v1/portfolio/stress-test", {"scenario_name": "bad shock", "assets": [{"name": "A", "quantity": 1, "current_price": 100}], "sector_shocks": {"TECH": True}}),
        ("/api/v1/finance/budget", {"monthly_income": 50000, "monthly_expenses": {"groceries": True}}),
    ],
)
def test_financial_numeric_collections_reject_nested_json_booleans(path, payload):
    response = client.post(path, json=payload)
    assert response.status_code == 422, (path, payload, response.text)
