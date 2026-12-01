from fastapi.testclient import TestClient
from app import main

client = TestClient(main.app)
PATH = "/api/v1/research/portfolio-risk/propagate"


def sample_graph():
    return {
        "scenario_name": "Banking cascade",
        "nodes": [
            {"id": "Bank", "value": 100},
            {"id": "Payments", "value": 100},
            {"id": "Retail", "value": 100},
        ],
        "edges": [
            {"source": "Bank", "target": "Payments", "transmission_percent": 50, "relation": "credit"},
            {"source": "Payments", "target": "Retail", "transmission_percent": 50, "relation": "operations"},
        ],
        "direct_shocks": {"Bank": -40},
    }


def test_research_propagation_api_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("FINAI_ENABLE_DAG_STRESS_PROPAGATION", raising=False)
    response = client.post(PATH, json=sample_graph())
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "FEATURE_DISABLED"
    features = client.get("/api/v1/system/capabilities").json()["research_features"]
    assert "dag_stress_propagation" not in features


def test_feature_flag_runs_graph_and_returns_explainable_trace(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_DAG_STRESS_PROPAGATION", "true")
    response = client.post(PATH, json=sample_graph())
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "SIMULATED"
    analysis = payload["analysis"]
    assert analysis["baseline_total_value"] == 300.0
    assert analysis["stressed_total_value"] == 230.0
    by_id = {row["id"]: row for row in analysis["positions"]}
    assert by_id["Payments"]["final_shock_percent"] == -20.0
    assert by_id["Retail"]["final_shock_percent"] == -10.0
    assert by_id["Retail"]["propagation_trace"]["incoming_contributions"][0]["relation"] == "operations"
    assert "not causal discovery" in " ".join(analysis["xai"]["limitations"])
    features = client.get("/api/v1/system/capabilities").json()["research_features"]
    assert "dag_stress_propagation" in features


def test_propagation_api_rejects_cycles_and_unknown_shocks(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_DAG_STRESS_PROPAGATION", "1")
    cyclic = sample_graph()
    cyclic["edges"].append({"source": "Retail", "target": "Bank", "transmission_percent": 10})
    response = client.post(PATH, json=cyclic)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_SCENARIO"

    unknown = sample_graph()
    unknown["direct_shocks"] = {"missing": -10}
    response = client.post(PATH, json=unknown)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_SCENARIO"


def test_propagation_api_rejects_invalid_schema_and_bounds(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_DAG_STRESS_PROPAGATION", "yes")
    invalid = sample_graph()
    invalid["nodes"] = []
    assert client.post(PATH, json=invalid).status_code == 422

    invalid = sample_graph()
    invalid["edges"][0]["transmission_percent"] = 101
    assert client.post(PATH, json=invalid).status_code == 422

    invalid = sample_graph()
    invalid["unexpected"] = "not allowed"
    assert client.post(PATH, json=invalid).status_code == 422
