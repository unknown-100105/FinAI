"""API contracts for the opt-in cyclic stress propagation research engine."""
from fastapi.testclient import TestClient
from app import main

client = TestClient(main.app)
PATH = "/api/v1/research/portfolio-risk/cyclic/propagate"


def graph():
    return {
        "scenario_name": "Bank-payment feedback",
        "nodes": [
            {"id": "Bank", "value": 100},
            {"id": "Payments", "value": 100},
        ],
        "edges": [
            {"source": "Bank", "target": "Payments", "transmission_percent": 50, "relation": "credit"},
            {"source": "Payments", "target": "Bank", "transmission_percent": 40, "relation": "settlement"},
        ],
        "direct_shocks": {"Bank": -40},
    }


def test_cyclic_api_stream_size_guard_rejects_large_json_before_validation():
    body = b'{"scenario_name":"' + (b"x" * (1024 * 1024)) + b'"}'
    response = client.post(PATH, content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 413
    assert response.json()["code"] == "RESEARCH_BODY_TOO_LARGE"
    assert response.json()["limit_bytes"] == 1024 * 1024


def test_cyclic_research_api_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("FINAI_ENABLE_CYCLIC_STRESS_PROPAGATION", raising=False)
    response = client.post(PATH, json=graph())
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "FEATURE_DISABLED"
    assert "cyclic_stress_propagation" not in client.get(
        "/api/v1/system/capabilities"
    ).json()["research_features"]


def test_cyclic_api_returns_fixed_point_and_explanation(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_CYCLIC_STRESS_PROPAGATION", "true")
    response = client.post(PATH, json=graph())
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "SIMULATED"
    analysis = payload["analysis"]
    by_id = {row["id"]: row for row in analysis["positions"]}
    assert abs(by_id["Bank"]["final_shock_percent"] - (-50)) < 0.00001
    assert abs(by_id["Payments"]["final_shock_percent"] - (-25)) < 0.00001
    assert analysis["baseline_total_value"] == 200
    assert analysis["stressed_total_value"] == 125
    assert analysis["status"] == "CONVERGED"
    assert analysis["iterations"] > 1
    assert analysis["final_max_delta_percent"] <= analysis["tolerance_percent"]
    assert by_id["Bank"]["propagation_trace"]["incoming_contributions"][0]["relation"] == "settlement"
    assert "not causal discovery" in " ".join(analysis["xai"]["limitations"])
    assert "cyclic_stress_propagation" in client.get(
        "/api/v1/system/capabilities"
    ).json()["research_features"]


def test_cyclic_api_rejects_unknown_shocks_and_nonconvergent_limits(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_CYCLIC_STRESS_PROPAGATION", "1")
    payload = graph()
    payload["direct_shocks"] = {"Unknown": -10}
    response = client.post(PATH, json=payload)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_SCENARIO"

    payload = graph()
    payload["max_iterations"] = 1
    response = client.post(PATH, json=payload)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_SCENARIO"


def test_cyclic_api_rejects_invalid_schema_bounds_and_strict_iteration_type(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_CYCLIC_STRESS_PROPAGATION", "yes")
    payload = graph()
    payload["nodes"] = []
    assert client.post(PATH, json=payload).status_code == 422

    payload = graph()
    payload["edges"][0]["transmission_percent"] = 101
    assert client.post(PATH, json=payload).status_code == 422

    payload = graph()
    payload["max_iterations"] = True
    assert client.post(PATH, json=payload).status_code == 422

    payload = graph()
    payload["unexpected"] = "reject"
    assert client.post(PATH, json=payload).status_code == 422
