from fastapi.testclient import TestClient

from app.main import app


def test_model_recommendation_api_explains_keyless_default():
    response = TestClient(app).get("/api/v1/models/recommendation", params={"task": "risk"})
    assert response.status_code == 200
    body = response.json()
    assert body["profile"] == "recommended"
    assert body["selected_engine"] == "deterministic_risk_budget"
    assert body["weights_downloaded_to_client"] is False


def test_model_recommendation_api_marks_missing_provider_degraded():
    response = TestClient(app).get("/api/v1/models/recommendation", params={"task": "sentiment"})
    assert response.status_code == 200
    assert response.json()["status"] == "DEGRADED_NO_PROVIDER"


def test_model_recommendation_api_rejects_unknown_task():
    response = TestClient(app).get("/api/v1/models/recommendation", params={"task": "magic"})
    assert response.status_code == 422



def test_model_taxonomy_api_preserves_all_32_categories_and_unresolved_terms():
    response = TestClient(app).get("/api/v1/models/taxonomy")
    assert response.status_code == 200
    body = response.json()
    assert body["catalogue_only"] is True
    categories = body["categories"]
    assert len(categories) == 32
    assert categories[0]["category"] == "Language & Reasoning"
    assert categories[-1]["category"] == "Meta-intelligence"
    assert {item["category"] for item in categories} >= {
        "Classical ML", "Statistical Forecasting", "Causal AI",
        "Financial & Quantitative", "Non-model Intelligence Engines",
    }
    assert body["unresolved_terms"]["stair"].startswith("Preserved literally")
    assert body["unresolved_terms"]["STAI"].startswith("Unresolved")
    assert body["unresolved_terms"]["EPO"].startswith("Unresolved")


def test_model_taxonomy_exposes_explicit_llm_family_inventory_without_overclaiming():
    response = TestClient(app).get("/api/v1/models/taxonomy")
    assert response.status_code == 200
    families = {item["family"]: item for item in response.json()["model_families"]}
    required = {
        "LLM", "SLM", "VLM", "MLLM", "LRM", "MoE",
        "Embedding models", "Reranker models", "SSM / Mamba",
        "Graph neural networks", "Causal models / SCM",
        "Reinforcement learning models", "Multi-agent models",
        "World models", "Computer vision models", "Speech/audio models",
    }
    assert required <= set(families)
    assert families["SLM"]["status"] == "catalogue_only"
    assert families["World models"]["status"] == "research_only"
    assert families["Computer vision models"]["status"] == "not_implemented"



def test_model_recommendation_api_uses_grounded_template_for_explanation_without_provider():
    response = TestClient(app).get(
        "/api/v1/models/recommendation",
        params={"task": "explanation"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["selected_engine"] == "evidence_grounded_response"
    assert body["availability"] == "DEGRADED_TEMPLATE_ONLY"
    assert body["hosted_inference_required"] is False
    assert body["remote_data_consent_required"] is False
    assert body["canonical_selection"]["selected_engine"] == "EVIDENCE_GROUNDED_TEMPLATE"
