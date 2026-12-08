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
