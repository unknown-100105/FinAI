from fastapi.testclient import TestClient
from app import main

client = TestClient(main.app)
PATH = "/api/v1/research/concepts"


def test_concept_research_api_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("FINAI_ENABLE_CONCEPT_BOTTLENECK", raising=False)
    response = client.post(PATH, json={"text": "emergency fund"})
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "FEATURE_DISABLED"
    assert "concept_bottleneck" not in client.get("/api/v1/system/capabilities").json()["research_features"]


def test_feature_flag_exposes_multilingual_analysis(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_CONCEPT_BOTTLENECK", "true")
    response = client.post(PATH, json={"text": "அவசர நிதி உருவாக்க வேண்டும்", "mode": "multilingual"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ANALYZED"
    assert payload["analysis"]["model"] == "lexicon_concept_bottleneck_candidate"
    assert payload["analysis"]["concepts"][0]["concept_id"] == "emergency_fund"
    assert "concept_bottleneck" in client.get("/api/v1/system/capabilities").json()["research_features"]


def test_feature_flag_supports_negation_polarity(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_CONCEPT_BOTTLENECK", "1")
    response = client.post(PATH, json={"text": "I do not have debt but interest cost"})
    assert response.status_code == 200
    concepts = {item["concept_id"]: item for item in response.json()["analysis"]["concepts"]}
    assert concepts["debt"]["polarity"] == "negated"
    assert "borrowing_cost_review" not in {
        item["rule_id"] for item in response.json()["analysis"]["rule_inferences"]
    }


def test_feature_flag_rejects_empty_text_and_extra_fields(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_CONCEPT_BOTTLENECK", "1")
    assert client.post(PATH, json={"text": " "}).status_code == 422
    assert client.post(PATH, json={"text": "budget", "unknown": "ignored"}).status_code == 422
    assert client.post(PATH, json={"text": "budget", "top_k": 21}).status_code == 422


def test_feature_flag_is_truthy_only_for_documented_values(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_CONCEPT_BOTTLENECK", "on")
    response = client.post(PATH, json={"text": "budget"})
    assert response.status_code == 404
