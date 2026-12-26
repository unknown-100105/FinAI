import numpy as np
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_causal_risk_lab_graph_and_architecture_are_explicitly_research_only():
    graph = client.get("/api/v1/causal-risk/graph")
    architecture = client.get("/api/v1/causal-risk/architecture")

    assert graph.status_code == 200
    assert len(graph.json()["nodes"]) >= 8
    assert graph.json()["graph_validation"] == []

    assert architecture.status_code == 200
    payload = architecture.json()
    assert payload["status"] == "CAUSAL_RESEARCH_BASELINE"
    assert payload["causal_identification_established"] is False
    assert payload["market_prediction_validated"] is False
    assert payload["production_eligible"] is False


def test_counterfactual_runs_without_a_market_provider_and_reports_limit():
    response = client.post(
        "/api/v1/causal-risk/counterfactual",
        json={
            "shock": {"rates": 35, "credit": 20, "oil": 10},
            "allocation": {"equity": 55, "debt": 30, "gold": 10, "cash": 5},
            "include_tail_scenarios": True,
            "use_empirical_tail_dependence": True,
            "tail_distribution": "student_t_copula",
            "tail_degrees_of_freedom": 5,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert 0 <= payload["systemic_stress"] <= 100
    assert payload["tail_dependence"]["status"] == "UNAVAILABLE"
    assert payload["tail_dependence"]["used_empirical"] is False
    assert payload["tail_scenarios"]["scenario_count"] > 0
    assert payload["disclaimer"]


def test_caller_supplied_samples_produce_discovery_baselines():
    rng = np.random.default_rng(123)
    x1 = rng.normal(size=90)
    x2 = 0.7 * x1 + rng.normal(scale=0.25, size=90)
    x3 = rng.normal(size=90)
    samples = np.column_stack([x1, x2, x3])
    samples[1:, 2] += 0.5 * samples[:-1, 0]

    response = client.post(
        "/api/v1/causal-risk/discover/graph",
        json={
            "samples": samples.tolist(),
            "node_ids": ["rates", "credit", "equity"],
            "lags": 1,
            "threshold": 0.05,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "research_graph_ready"
    assert payload["node_ids"] == ["rates", "credit", "equity"]
    assert payload["contemporaneous"]["method"] == "NOTEARS-linear"
    assert "ridge" in payload["temporal"]["method"].lower()
    assert "not establish causal identification" in payload["semantics"]


def test_discovery_rejects_node_id_dimension_mismatch():
    response = client.post(
        "/api/v1/causal-risk/discover/graph",
        json={
            "samples": np.ones((24, 3)).tolist(),
            "node_ids": ["rates", "credit"],
        },
    )
    assert response.status_code == 422
    assert "node_ids length" in response.json()["detail"]


def test_tail_scenarios_accept_an_explicit_caller_supplied_correlation():
    response = client.post(
        "/api/v1/causal-risk/tail-scenarios",
        json={
            "shock": {"rates": 30, "oil": 20},
            "draws": 16,
            "seed": 19,
            "correlation": [[1.0, 0.4], [0.4, 1.0]],
            "distribution": "student_t_copula",
            "degrees_of_freedom": 5,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["distribution"] == "student_t_copula"
    assert payload["draws"] == 16
    assert payload["tail_quantile"] == 0.90
    assert payload["scenario_count"] == len(payload["scenarios"])
    assert 1 <= len(payload["scenarios"]) <= 16
