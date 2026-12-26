from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.trading_intelligence_api import router

app = FastAPI()
app.include_router(router)
client = TestClient(app)


def payload():
    return {
        "positions": [
            {"symbol": "AAA", "weight": 0.20, "annualized_volatility": 0.20},
            {"symbol": "BBB", "weight": 0.20, "annualized_volatility": 0.25},
        ],
        "correlations": {
            "AAA": {"AAA": 1.0, "BBB": 0.0},
            "BBB": {"AAA": 0.0, "BBB": 1.0},
        },
        "max_annualized_volatility": 0.30,
    }


def test_correlation_risk_endpoint_returns_portfolio_volatility_and_components():
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=payload())
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["decision"] == "WITHIN_VOLATILITY_LIMIT"
    assert result["candidate_included"] is False
    assert result["annualized_portfolio_volatility"] > 0
    assert {row["symbol"] for row in result["component_contributions"]} == {"AAA", "BBB"}
    assert result["component_contributions_sum_to_portfolio_volatility"] is True
    assert abs(sum(row["component_contribution_percent"] for row in result["component_contributions"]) - 100.0) < 1e-6
    assert result["diversification_ratio"] >= 1.0


def test_candidate_is_included_in_volatility_limit_and_abstains_on_breach():
    data = payload()
    data["candidate"] = {
        "symbol": "CCC", "weight": 0.50, "annualized_volatility": 0.80
    }
    from datetime import datetime, timezone
    data["observed_at"] = datetime.now(timezone.utc).isoformat()
    data["correlations"] = {
        "AAA": {"AAA": 1.0, "BBB": 0.0, "CCC": 0.0},
        "BBB": {"AAA": 0.0, "BBB": 1.0, "CCC": 0.0},
        "CCC": {"AAA": 0.0, "BBB": 0.0, "CCC": 1.0},
    }
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["candidate_included"] is True
    assert result["limit_breached"] is True
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "CORRELATED_PORTFOLIO_VOLATILITY_LIMIT"
    assert result["existing_portfolio_limit_breached_before_candidate"] is False
    assert result["candidate_caused_volatility_limit_breach"] is True
    assert result["candidate_marginal_volatility_change_percent"] > 0


def test_incomplete_correlation_matrix_fails_closed():
    data = payload()
    del data["correlations"]["BBB"]["AAA"]
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 422


def test_non_psd_correlation_matrix_fails_closed():
    data = payload()
    data["correlations"] = {
        "AAA": {"AAA": 1.0, "BBB": 0.9, "CCC": -0.9},
        "BBB": {"AAA": 0.9, "BBB": 1.0, "CCC": 0.9},
        "CCC": {"AAA": -0.9, "BBB": 0.9, "CCC": 1.0},
    }
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 422


def test_boolean_numeric_input_is_not_coerced_to_float():
    data = payload()
    data["positions"][0]["weight"] = True
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 422


def test_correlation_risk_reports_signed_component_contributions_for_hedges():
    data = payload()
    data["positions"][1]["weight"] = -0.04
    data["correlations"] = {
        "AAA": {"AAA": 1.0, "BBB": 0.5},
        "BBB": {"AAA": 0.5, "BBB": 1.0},
    }
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["component_contributions_sum_to_portfolio_volatility"] is True
    assert any(row["component_volatility_contribution"] < 0 for row in result["component_contributions"])
    assert abs(sum(row["component_contribution_percent"] for row in result["component_contributions"]) - 100.0) < 1e-6
    assert result["diversification_ratio"] > 1.0


def test_zero_volatility_portfolio_has_no_undefined_diversification_ratio():
    data = payload()
    data["positions"] = [{"symbol": "CASH", "weight": 0.0, "annualized_volatility": 0.0}]
    data["correlations"] = {"CASH": {"CASH": 1.0}}
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["annualized_portfolio_volatility"] == 0.0
    assert result["diversification_ratio"] is None
    assert result["component_contributions_sum_to_portfolio_volatility"] is True

def test_candidate_correlation_preview_abstains_when_observation_is_stale():
    from datetime import datetime, timedelta, timezone
    data = payload()
    data["candidate"] = {"symbol": "CCC", "weight": 0.05, "annualized_volatility": 0.20}
    data["correlations"] = {
        "AAA": {"AAA": 1.0, "BBB": 0.0, "CCC": 0.0},
        "BBB": {"AAA": 0.0, "BBB": 1.0, "CCC": 0.0},
        "CCC": {"AAA": 0.0, "BBB": 0.0, "CCC": 1.0},
    }
    data["observed_at"] = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "MARKET_DATA_STALE"
    assert result["freshness_status"] == "STALE"
    assert result["orders_created"] == 0
    assert result["live_execution"] is False


def test_candidate_correlation_preview_abstains_when_timestamp_is_missing():
    data = payload()
    data["candidate"] = {"symbol": "CCC", "weight": 0.05, "annualized_volatility": 0.20}
    data["correlations"] = {
        "AAA": {"AAA": 1.0, "BBB": 0.0, "CCC": 0.0},
        "BBB": {"AAA": 0.0, "BBB": 1.0, "CCC": 0.0},
        "CCC": {"AAA": 0.0, "BBB": 0.0, "CCC": 1.0},
    }
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "MARKET_DATA_FRESHNESS_UNVERIFIED"
    assert result["freshness_status"] == "UNVERIFIED"


def test_candidate_correlation_preview_rejects_timezone_naive_timestamp():
    data = payload()
    data["candidate"] = {"symbol": "CCC", "weight": 0.05, "annualized_volatility": 0.20}
    data["correlations"] = {
        "AAA": {"AAA": 1.0, "BBB": 0.0, "CCC": 0.0},
        "BBB": {"AAA": 0.0, "BBB": 1.0, "CCC": 0.0},
        "CCC": {"AAA": 0.0, "BBB": 0.0, "CCC": 1.0},
    }
    data["observed_at"] = "2026-12-09T00:00:00"
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 422


def test_candidate_correlation_preview_abstains_on_future_observation():
    from datetime import datetime, timedelta, timezone
    data = payload()
    data["candidate"] = {"symbol": "CCC", "weight": 0.05, "annualized_volatility": 0.20}
    data["correlations"] = {
        "AAA": {"AAA": 1.0, "BBB": 0.0, "CCC": 0.0},
        "BBB": {"AAA": 0.0, "BBB": 1.0, "CCC": 0.0},
        "CCC": {"AAA": 0.0, "BBB": 0.0, "CCC": 1.0},
    }
    data["observed_at"] = (datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat()
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "MARKET_DATA_FRESHNESS_UNVERIFIED"
    assert result["freshness_status"] == "FUTURE"
    assert result["orders_created"] == 0


def test_correlation_preview_rejects_boolean_freshness_age_limit():
    data = payload()
    data["max_data_age_seconds"] = True
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 422
    assert "max_data_age_seconds" in response.text

def test_existing_portfolio_volatility_breach_is_not_reported_as_within_limit():
    data = payload()
    data["max_annualized_volatility"] = 0.05
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["limit_breached"] is True
    assert result["candidate_included"] is False
    assert result["decision"] == "LIMIT_BREACHED"
    assert result["reason"] == "EXISTING_PORTFOLIO_VOLATILITY_LIMIT"


def test_candidate_does_not_get_blame_for_preexisting_volatility_breach():
    data = payload()
    data["max_annualized_volatility"] = 0.05
    data["candidate"] = {
        "symbol": "CCC", "weight": 0.05, "annualized_volatility": 0.10
    }
    data["correlations"] = {
        "AAA": {"AAA": 1.0, "BBB": 0.0, "CCC": 0.0},
        "BBB": {"AAA": 0.0, "BBB": 1.0, "CCC": 0.0},
        "CCC": {"AAA": 0.0, "BBB": 0.0, "CCC": 1.0},
    }
    from datetime import datetime, timezone
    data["observed_at"] = datetime.now(timezone.utc).isoformat()
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["decision"] == "NO_TRADE"
    assert result["limit_breached"] is True
    assert result["existing_portfolio_limit_breached_before_candidate"] is True
    assert result["candidate_caused_volatility_limit_breach"] is False


def test_candidate_marginal_percentage_is_null_for_zero_risk_baseline():
    data = payload()
    data["positions"] = [{"symbol": "CASH", "weight": 0.0, "annualized_volatility": 0.0}]
    data["candidate"] = {
        "symbol": "CCC", "weight": 0.10, "annualized_volatility": 0.20
    }
    data["correlations"] = {
        "CASH": {"CASH": 1.0, "CCC": 0.0},
        "CCC": {"CASH": 0.0, "CCC": 1.0},
    }
    from datetime import datetime, timezone
    data["observed_at"] = datetime.now(timezone.utc).isoformat()
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["existing_portfolio_volatility_before_candidate"] == 0.0
    assert result["candidate_marginal_volatility_change_percent"] is None
    assert result["candidate_caused_volatility_limit_breach"] is False


def test_preexisting_volatility_breach_has_existing_portfolio_reason_with_candidate():
    data = payload()
    data["max_annualized_volatility"] = 0.05
    data["candidate"] = {
        "symbol": "CCC", "weight": 0.05, "annualized_volatility": 0.10
    }
    data["correlations"] = {
        "AAA": {"AAA": 1.0, "BBB": 0.0, "CCC": 0.0},
        "BBB": {"AAA": 0.0, "BBB": 1.0, "CCC": 0.0},
        "CCC": {"AAA": 0.0, "BBB": 0.0, "CCC": 1.0},
    }
    from datetime import datetime, timezone
    data["observed_at"] = datetime.now(timezone.utc).isoformat()
    response = client.post("/api/v1/trading-intelligence/portfolio/correlation-risk", json=data)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["decision"] == "NO_TRADE"
    assert result["reason"] == "EXISTING_PORTFOLIO_VOLATILITY_LIMIT"
    assert result["existing_portfolio_limit_breached_before_candidate"] is True
    assert result["candidate_caused_volatility_limit_breach"] is False
