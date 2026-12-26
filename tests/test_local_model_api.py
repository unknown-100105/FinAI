from types import SimpleNamespace
from fastapi.testclient import TestClient

import app.main as main
from app.main import app

client = TestClient(app)


def test_local_model_status_is_truthful_when_unconfigured(monkeypatch):
    monkeypatch.delenv("FINAI_LOCAL_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("FINAI_LOCAL_LLM_MODEL", raising=False)
    response = client.get("/api/v1/system/local-model-status")
    assert response.status_code == 200
    assert response.json()["status"] == "NOT_CONFIGURED"
    assert response.json()["configured"] is False


def test_readiness_does_not_equate_api_health_with_product_readiness(monkeypatch):
    monkeypatch.delenv("FINAI_LOCAL_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("FINAI_LOCAL_LLM_MODEL", raising=False)
    response = client.get("/api/v1/system/readiness")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "CORE_API_READY"
    assert body["capabilities"]["finance_calculators"]["status"] == "READY"
    assert body["capabilities"]["chat"]["status"] == "DETERMINISTIC_AND_RETRIEVAL_ONLY"
    assert body["capabilities"]["market_data"] == {"status": "NOT_CONFIGURED", "live_data": False}
    assert body["capabilities"]["historical_market_data"]["status"] in {"DATABASE_PRESENT", "IMPORT_READY_EMPTY"}
    assert body["capabilities"]["historical_market_data"]["live_data"] is False
    assert body["capabilities"]["trading_analysis"]["status"] == "USER_DATA_REQUIRED"
    assert body["capabilities"]["paper_trading"] == {"status": "SIMULATION_ONLY", "broker_connected": False}
    assert body["capabilities"]["broker_execution"]["status"] == "DISABLED"
    assert body["capabilities"]["hosted_model_inference"]["status"] == "DISABLED"
    assert "does not certify" in body["note"]


def test_chat_uses_local_model_for_general_questions_and_preserves_evidence(monkeypatch):
    class FixtureRetriever:
        def retrieve(self, query, top_k=5):
            assert query == "Explain yield curves"
            assert top_k == 3
            return [
                SimpleNamespace(
                    document_id=9,
                    title="Yield curve basics",
                    source="Fixture",
                    date="2026-01-01",
                    url="https://example.org/yield",
                    text="A yield curve plots yields against maturities for comparable debt.",
                    lexical_score=1.0,
                    semantic_score=None,
                    fused_score=0.02,
                    retrieval_method="lexical_rrf",
                    retrieval_warning="Lexical-only retrieval.",
                )
            ]

    captured = {}

    def fake_generate(**kwargs):
        captured.update(kwargs)
        return {
            "status": "GENERATED_LOCAL",
            "provider": "openai_compatible_loopback",
            "model_id": "qwen-local",
            "response": "A yield curve compares yields for different maturities [1].",
            "evidence_count": 1,
        }

    monkeypatch.setattr(main, "_get_chat_knowledge_retriever", lambda: FixtureRetriever())
    monkeypatch.setattr(main, "generate_local_grounded_answer", fake_generate)
    response = client.post("/api/v1/chat", json={
        "text": "Explain yield curves", "language": "Tamil", "persona": "stern",
    })
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "GENERATED_LOCAL"
    assert body["model"]["model_id"] == "qwen-local"
    assert body["rag"]["evidence_count"] == 1
    assert "https://example.org/yield" in body["rag"]["documents"][0]["url"]
    assert captured["language"] == "Tamil"
    assert captured["persona"] == "stern"
    assert captured["evidence"][0]["title"] == "Yield curve basics"


def test_chat_keeps_deterministic_finance_results_ahead_of_local_model(monkeypatch):
    called = {"value": False}

    def fail_if_called(**_kwargs):
        called["value"] = True
        raise AssertionError("The language model must not replace deterministic calculations.")

    monkeypatch.setattr(main, "generate_local_grounded_answer", fail_if_called)
    response = client.post("/api/v1/chat", json={
        "text": "EMI for ₹10 lakh at 8.5% for 20 years", "persona": "hype",
    })
    assert response.status_code == 200
    assert response.json()["intent"] == "EMI_QUERY"
    assert response.json()["result"]["monthly_emi"] == 8678.23
    assert called["value"] is False


def test_chat_accepts_only_supported_finai_personas():
    accepted = {"neutral", "encouraging", "strict", "hype", "stern"}
    for persona in accepted:
        response = client.post("/api/v1/chat", json={"text": "Hello", "persona": persona})
        assert response.status_code == 200
    rejected = client.post("/api/v1/chat", json={"text": "Hello", "persona": "unrestricted"})
    assert rejected.status_code == 422
