from fastapi.testclient import TestClient

from app.main import app
from trading_intelligence.correlation_estimation import estimate_return_risk

client = TestClient(app)


def sample_returns():
    base = [((index % 7) - 3) / 1000 for index in range(30)]
    return {"AAA": base, "BBB": [value * 0.8 + ((index % 3) - 1) / 5000 for index, value in enumerate(base)]}


def test_estimator_returns_complete_symmetric_shrunk_matrix():
    result = estimate_return_risk(sample_returns(), periods_per_year=252, shrinkage=0.2)
    matrix = result["correlations"]
    assert result["observations"] == 30
    assert matrix["AAA"]["AAA"] == 1.0
    assert matrix["BBB"]["BBB"] == 1.0
    assert matrix["AAA"]["BBB"] == matrix["BBB"]["AAA"]
    assert abs(matrix["AAA"]["BBB"]) <= 1
    assert result["annualized_volatility"]["AAA"] > 0


def test_diagonal_shrinkage_reduces_absolute_cross_correlation():
    returns = sample_returns()
    raw = estimate_return_risk(returns, shrinkage=0)
    shrunk = estimate_return_risk(returns, shrinkage=0.5)
    assert abs(shrunk["correlations"]["AAA"]["BBB"]) <= abs(raw["correlations"]["AAA"]["BBB"]) + 1e-10


def test_constant_series_has_defined_zero_volatility_and_zero_cross_correlation():
    result = estimate_return_risk({"AAA": [0.0] * 20, "BBB": [0.001] * 20})
    assert result["annualized_volatility"]["AAA"] == 0
    assert result["correlations"]["AAA"]["BBB"] == 0


def test_estimator_rejects_misaligned_series_and_boolean_values():
    returns = sample_returns()
    returns["BBB"] = returns["BBB"][:-1]
    try:
        estimate_return_risk(returns)
    except ValueError as exc:
        assert "same observation count" in str(exc)
    else:
        raise AssertionError("misaligned series must be rejected")
    returns = sample_returns()
    returns["AAA"][0] = True
    try:
        estimate_return_risk(returns)
    except ValueError as exc:
        assert "not boolean" in str(exc)
    else:
        raise AssertionError("boolean return must be rejected")


def test_estimator_rejects_non_finite_and_returns_below_minus_one():
    returns = sample_returns()
    returns["AAA"][0] = float("nan")
    try:
        estimate_return_risk(returns)
    except ValueError as exc:
        assert "finite" in str(exc)
    else:
        raise AssertionError("NaN must be rejected")
    returns = sample_returns()
    returns["AAA"][0] = -1.0
    try:
        estimate_return_risk(returns)
    except ValueError as exc:
        assert "greater than -1" in str(exc)
    else:
        raise AssertionError("return <= -1 must be rejected")


def test_estimator_api_exposes_method_and_no_live_execution_claim():
    response = client.post("/api/v1/portfolio-risk/estimate-correlation", json={
        "returns": sample_returns(), "periods_per_year": 252, "shrinkage": 0.15
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ESTIMATED_FROM_SUPPLIED_RETURNS"
    assert body["observations"] == 30
    assert "sample covariance" in body["method"]
    assert any("not authenticated" in item for item in body["limitations"])


def test_estimator_api_rejects_unknown_fields_and_invalid_shrinkage():
    unknown = client.post("/api/v1/portfolio-risk/estimate-correlation", json={
        "returns": sample_returns(), "shrinkage": 0.1, "shrinkage_factor": 0.2
    })
    assert unknown.status_code == 422
    invalid = client.post("/api/v1/portfolio-risk/estimate-correlation", json={
        "returns": sample_returns(), "shrinkage": 1.1
    })
    assert invalid.status_code == 422


def test_estimator_api_marks_missing_timestamp_unverified_and_non_executable():
    response = client.post("/api/v1/portfolio-risk/estimate-correlation", json={
        "returns": sample_returns()
    })
    assert response.status_code == 200
    body = response.json()
    assert body["freshness"] == "UNVERIFIED_TIMESTAMP_NOT_SUPPLIED"
    assert body["orders_created"] == 0
    assert body["live_execution"] is False


def test_estimator_api_marks_old_timestamp_stale_without_authorizing_use():
    response = client.post("/api/v1/portfolio-risk/estimate-correlation", json={
        "returns": sample_returns(),
        "observed_at": "2020-01-01T00:00:00Z",
        "max_data_age_seconds": 300,
    })
    assert response.status_code == 200
    body = response.json()
    assert body["freshness"] == "STALE"
    assert body["data_age_seconds"] > 300
    assert "caller-asserted" not in body["freshness_warning"]


def test_estimator_api_rejects_naive_and_future_timestamps():
    naive = client.post("/api/v1/portfolio-risk/estimate-correlation", json={
        "returns": sample_returns(), "observed_at": "2026-12-09T00:00:00"
    })
    assert naive.status_code == 422
    future = client.post("/api/v1/portfolio-risk/estimate-correlation", json={
        "returns": sample_returns(), "observed_at": "2099-01-01T00:00:00Z"
    })
    assert future.status_code == 422


def test_estimator_api_rejects_invalid_freshness_window():
    response = client.post("/api/v1/portfolio-risk/estimate-correlation", json={
        "returns": sample_returns(), "max_data_age_seconds": 0
    })
    assert response.status_code == 422
