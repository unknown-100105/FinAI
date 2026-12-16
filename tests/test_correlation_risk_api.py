from datetime import datetime, timezone
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_correlation_preview_exposes_candidate_abstention_without_order():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.5, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.5, "annualized_volatility": 0.2, "candidate": True},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 1},
            "BBB": {"AAA": 1, "BBB": 1},
        },
        "max_annualized_volatility": 0.15,
        "observed_at": datetime.now(timezone.utc).isoformat(),
    })
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "NO_TRADE"
    assert body["reason"] == "CORRELATED_PORTFOLIO_VOLATILITY_LIMIT"
    assert body["preview_only"] is True
    assert body["orders_created"] == 0
    assert body["live_execution"] is False


def test_correlation_preview_rejects_incomplete_matrix():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [{"symbol": "AAA", "weight": 0.5, "annualized_volatility": 0.2}],
        "correlations": {"AAA": {}},
        "max_annualized_volatility": 0.3,
    })
    assert response.status_code == 422


def test_correlation_preview_rejects_non_psd_matrix():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": symbol, "weight": 0.2, "annualized_volatility": 0.2}
            for symbol in ("AAA", "BBB", "CCC")
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0.9, "CCC": 0.9},
            "BBB": {"AAA": 0.9, "BBB": 1, "CCC": -0.9},
            "CCC": {"AAA": 0.9, "BBB": -0.9, "CCC": 1},
        },
        "max_annualized_volatility": 0.3,
    })
    assert response.status_code == 422


def test_correlation_preview_rejects_candidate_marker_before_final_row():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2, "candidate": True},
            {"symbol": "BBB", "weight": 0.2, "annualized_volatility": 0.2},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0},
            "BBB": {"AAA": 0, "BBB": 1},
        },
        "max_annualized_volatility": 0.3,
    })
    assert response.status_code == 422
    assert "exactly one final position" in response.json()["detail"]


def test_correlation_preview_rejects_multiple_candidate_markers():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2, "candidate": True},
            {"symbol": "BBB", "weight": 0.2, "annualized_volatility": 0.2, "candidate": True},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0},
            "BBB": {"AAA": 0, "BBB": 1},
        },
        "max_annualized_volatility": 0.3,
    })
    assert response.status_code == 422
    assert "exactly one final position" in response.json()["detail"]


def test_correlation_preview_rejects_non_boolean_candidate_marker():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2, "candidate": "true"},
        ],
        "correlations": {"AAA": {"AAA": 1}},
        "max_annualized_volatility": 0.3,
    })
    assert response.status_code == 422
    assert "candidate marker must be a boolean" in response.json()["detail"]


def test_correlation_preview_rejects_misspelled_position_fields():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2, "annualized_volatiltiy": 0.2},
        ],
        "correlations": {"AAA": {"AAA": 1}},
        "max_annualized_volatility": 0.3,
    })
    assert response.status_code == 422
    assert "unsupported fields" in response.json()["detail"]


def test_correlation_preview_rejects_unknown_top_level_fields():
    data = {
        "positions": [{"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2}],
        "correlations": {"AAA": {"AAA": 1.0}},
        "max_annualized_volatility": 0.3,
        "max_annualised_volatility": 0.3,
    }
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json=data)
    assert response.status_code == 422



def test_candidate_correlation_preview_fails_closed_without_timestamp():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.2, "annualized_volatility": 0.2, "candidate": True},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0},
            "BBB": {"AAA": 0, "BBB": 1},
        },
        "max_annualized_volatility": 0.5,
    })
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "NO_TRADE"
    assert body["reason"] == "MARKET_DATA_FRESHNESS_UNVERIFIED"
    assert body["freshness"] == "UNVERIFIED_TIMESTAMP_NOT_SUPPLIED"
    assert body["freshness_is_authenticated"] is False
    assert body["decision"] == "NO_TRADE"
    assert body["reason"] == "MARKET_DATA_FRESHNESS_UNVERIFIED"
    assert body["preview_only"] is True
    assert body["orders_created"] == 0


def test_candidate_correlation_preview_fails_closed_when_timestamp_is_stale():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.2, "annualized_volatility": 0.2, "candidate": True},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0},
            "BBB": {"AAA": 0, "BBB": 1},
        },
        "max_annualized_volatility": 0.5,
        "observed_at": "2020-01-01T00:00:00Z",
        "max_data_age_seconds": 300,
    })
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "NO_TRADE"
    assert body["reason"] == "MARKET_DATA_STALE_OR_MISSING"
    assert body["freshness"] == "STALE"
    assert body["decision"] == "NO_TRADE"
    assert body["reason"] == "MARKET_DATA_STALE_OR_MISSING"
    assert body["preview_only"] is True
    assert body["orders_created"] == 0
    assert body["data_age_seconds"] > 300


def test_candidate_correlation_preview_rejects_naive_and_future_timestamps():
    base = {
        "positions": [
            {"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.2, "annualized_volatility": 0.2, "candidate": True},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0},
            "BBB": {"AAA": 0, "BBB": 1},
        },
        "max_annualized_volatility": 0.5,
    }
    naive = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        **base, "observed_at": "2026-12-09T17:00:00"
    })
    assert naive.status_code == 422
    future = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        **base, "observed_at": "2099-01-01T00:00:00Z"
    })
    assert future.status_code == 422


def test_candidate_correlation_preview_rejects_boolean_age_limit():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.2, "annualized_volatility": 0.2, "candidate": True},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0},
            "BBB": {"AAA": 0, "BBB": 1},
        },
        "max_annualized_volatility": 0.5,
        "observed_at": "2026-12-09T17:59:00+05:30",
        "max_data_age_seconds": True,
    })
    assert response.status_code == 422



def test_candidate_correlation_preview_rejects_non_finite_age_limit():
    base = {
        "positions": [
            {"symbol": "AAA", "weight": 0.2, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.2, "annualized_volatility": 0.2, "candidate": True},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0},
            "BBB": {"AAA": 0, "BBB": 1},
        },
        "max_annualized_volatility": 0.5,
        "observed_at": datetime.now(timezone.utc).isoformat(),
    }
    for invalid in ("nan", "inf", "-inf"):
        response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
            **base, "max_data_age_seconds": invalid
        })
        assert response.status_code == 422



def test_correlation_estimate_rejects_boolean_and_non_finite_age_windows():
    base = {
        "returns": {
            "AAA": [0.01, -0.02, 0.015, 0.004, -0.003],
            "BBB": [0.008, -0.01, 0.012, 0.002, -0.004],
        },
        "observed_at": datetime.now(timezone.utc).isoformat(),
    }
    for invalid in (True, False, "nan", "inf", "-inf", 0, -1, 86401):
        response = client.post(
            "/api/v1/portfolio-risk/estimate-correlation",
            json={**base, "max_data_age_seconds": invalid},
        )
        assert response.status_code == 422


def test_correlation_estimate_rejects_naive_and_future_observation_times():
    base = {
        "returns": {
            "AAA": [0.01, -0.02, 0.015, 0.004, -0.003],
            "BBB": [0.008, -0.01, 0.012, 0.002, -0.004],
        },
    }
    for observed_at in ("2026-12-09T18:00:00", "2099-01-01T00:00:00Z"):
        response = client.post(
            "/api/v1/portfolio-risk/estimate-correlation",
            json={**base, "observed_at": observed_at},
        )
        assert response.status_code == 422



def test_correlation_estimate_recent_timestamp_remains_review_only():
    response = client.post(
        "/api/v1/portfolio-risk/estimate-correlation",
        json={
            "returns": {
                "AAA": [0.01, -0.02, 0.015, 0.004, -0.003, 0.006, -0.008, 0.011, -0.004, 0.003, 0.009, -0.006, 0.002, 0.005, -0.007, 0.008, -0.001, 0.004, -0.003, 0.007],
                "BBB": [0.008, -0.01, 0.012, 0.002, -0.004, 0.005, -0.006, 0.009, -0.003, 0.002, 0.007, -0.004, 0.001, 0.004, -0.005, 0.006, -0.001, 0.003, -0.002, 0.005],
            },
            "observed_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["freshness"] == "RECENT_CALLER_ASSERTION"
    assert body["decision"] == "REVIEW_ONLY"
    assert body["reason"] == "FRESHNESS_IS_NOT_AUTHENTICATED"
    assert body["preview_only"] is True
    assert body["orders_created"] == 0
    assert body["live_execution"] is False



def test_correlation_preview_can_apply_pairwise_limit_to_same_portfolio_snapshot():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.4, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.4, "annualized_volatility": 0.2, "candidate": True},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": -0.96},
            "BBB": {"AAA": -0.96, "BBB": 1},
        },
        "max_annualized_volatility": 1.0,
        "max_absolute_correlation": 0.90,
        "correlation_observed_at": datetime.now(timezone.utc).isoformat(),
        "observed_at": datetime.now(timezone.utc).isoformat(),
    })
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "NO_TRADE"
    assert body["reason"] == "PAIRWISE_CORRELATION_LIMIT"
    assert body["pairwise_correlation_screen"]["blocked_pairs"][0]["absolute_correlation"] == 0.96
    assert body["orders_created"] == 0
    assert body["live_execution"] is False


def test_correlation_preview_pairwise_screen_fails_closed_on_missing_pair():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.4, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.4, "annualized_volatility": 0.2},
        ],
        "correlations": {
            "AAA": {"AAA": 1},
            "BBB": {"BBB": 1},
        },
        "max_annualized_volatility": 1.0,
        "max_absolute_correlation": 0.90,
        "correlation_observed_at": datetime.now(timezone.utc).isoformat(),
    })
    assert response.status_code == 422
    assert "every portfolio symbol" in response.json()["detail"]



def test_correlation_preview_pairwise_screen_rejects_explicit_null_pair():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.4, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.4, "annualized_volatility": 0.2},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": None},
            "BBB": {"AAA": None, "BBB": 1},
        },
        "max_annualized_volatility": 1.0,
        "max_absolute_correlation": 0.90,
        "correlation_observed_at": datetime.now(timezone.utc).isoformat(),
    })
    assert response.status_code == 422
    assert "numeric" in response.json()["detail"]



def test_correlation_preview_pairwise_limit_rejects_boolean_threshold():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.4, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.4, "annualized_volatility": 0.2},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0.2},
            "BBB": {"AAA": 0.2, "BBB": 1},
        },
        "max_annualized_volatility": 1.0,
        "max_absolute_correlation": True,
    })
    assert response.status_code == 422


def test_correlation_preview_preserves_freshness_and_pairwise_abstention_reasons():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.4, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.4, "annualized_volatility": 0.2, "candidate": True},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": -0.96},
            "BBB": {"AAA": -0.96, "BBB": 1},
        },
        "max_annualized_volatility": 1.0,
        "max_absolute_correlation": 0.90,
        "correlation_observed_at": datetime.now(timezone.utc).isoformat(),
        "observed_at": "2020-01-01T00:00:00Z",
        "max_data_age_seconds": 300,
    })
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "NO_TRADE"
    assert body["reason"] == "MARKET_DATA_STALE_OR_MISSING"
    assert body["no_trade_reasons"] == [
        "MARKET_DATA_STALE_OR_MISSING",
        "PAIRWISE_CORRELATION_LIMIT",
    ]
    assert body["freshness"] == "STALE"
    assert body["pairwise_correlation_screen"]["status"] == "NO_TRADE"
    assert body["orders_created"] == 0
    assert body["live_execution"] is False


def test_pairwise_correlation_preview_abstains_without_its_own_timestamp():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.4, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.4, "annualized_volatility": 0.2},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0.2},
            "BBB": {"AAA": 0.2, "BBB": 1},
        },
        "max_annualized_volatility": 1.0,
        "max_absolute_correlation": 0.90,
        "observed_at": datetime.now(timezone.utc).isoformat(),
    })
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "NO_TRADE"
    assert body["reason"] == "CORRELATION_FRESHNESS_UNVERIFIED"
    assert body["correlation_freshness"] == "UNVERIFIED_TIMESTAMP_NOT_SUPPLIED"
    assert body["no_trade_reasons"] == ["CORRELATION_FRESHNESS_UNVERIFIED"]
    assert body["orders_created"] == 0
    assert body["live_execution"] is False


def test_pairwise_correlation_preview_abstains_on_stale_independent_snapshot():
    response = client.post("/api/v1/portfolio-risk/correlation-preview", json={
        "positions": [
            {"symbol": "AAA", "weight": 0.4, "annualized_volatility": 0.2},
            {"symbol": "BBB", "weight": 0.4, "annualized_volatility": 0.2},
        ],
        "correlations": {
            "AAA": {"AAA": 1, "BBB": 0.2},
            "BBB": {"AAA": 0.2, "BBB": 1},
        },
        "max_annualized_volatility": 1.0,
        "max_absolute_correlation": 0.90,
        "correlation_observed_at": "2020-01-01T00:00:00Z",
        "max_correlation_age_seconds": 300,
    })
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "NO_TRADE"
    assert body["reason"] == "CORRELATION_ESTIMATES_STALE"
    assert body["correlation_freshness"] == "STALE"
    assert body["orders_created"] == 0
