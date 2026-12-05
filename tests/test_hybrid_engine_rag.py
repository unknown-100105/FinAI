import hashlib
from orchestrator.hybrid_engine import FinAIHybridEngine
from rag.hybrid_retriever import RetrievedDocument


class MockRetriever:
    def retrieve(self, query, top_k=5):
        return [
            RetrievedDocument(
                document_id=210522,
                title="RBI Payment System Data Requirements",
                source="test_source",
                date="2025-01-01",
                text="Payment system operators must store payment transaction data.",
                url="https://example.org/payment-data-guide",
                lexical_score=2.1,
                semantic_score=0.91,
                fused_score=0.032,
            )
        ]


def test_rag_capability_execution():
    engine = FinAIHybridEngine(rag_retriever=MockRetriever())

    result = engine.process(
        user_text="What documents are required for KYC?"
    )

    assert result["router"]["intent"] == "KYC_DOCUMENTS"
    assert result["execution_plan"]["capability"] == "rag"
    assert result["status"] == "RETRIEVED"
    assert result["stage"] == "rag"

    assert result["rag"]["retrieval_method"] == "hybrid_rrf"
    assert result["rag"]["evidence_count"] == 1
    assert result["rag"]["documents"][0]["document_id"] == 210522
    document = result["rag"]["documents"][0]
    assert document["url"] == "https://example.org/payment-data-guide"
    assert document["temporal"]["freshness_state"] == "STALE"
    assert document["temporal"]["date_verified"] is False
    assert document["temporal"]["warnings"]
    provenance = document["provenance"]
    assert provenance["evidence_id"].startswith("ev_")
    assert provenance["content_sha256"] == hashlib.sha256(document["text"].encode()).hexdigest()
    assert provenance["external_source_verified"] is False
    repeat = engine.process(user_text="What documents are required for KYC?")["rag"]["documents"][0]["provenance"]
    assert repeat["evidence_id"] == provenance["evidence_id"]
    assert repeat["content_sha256"] == provenance["content_sha256"]


def test_finance_path_is_unchanged():
    engine = FinAIHybridEngine()

    result = engine.process(
        user_text="Calculate EMI for 10 lakh at 8.5% for 20 years"
    )

    assert result["router"]["intent"] == "EMI_QUERY"
    assert result["execution_plan"]["capability"] == "finance_engine"
    assert result["status"] == "CALCULATED"
    assert result["stage"] == "finance_engine"

class LexicalOnlyRetriever:
    def retrieve(self, query, top_k=5):
        return [
            RetrievedDocument(
                document_id=210523,
                title="Offline KYC reference",
                source="local_fixture",
                date="2025-01-01",
                text="KYC documents are used to verify identity.",
                lexical_score=1.2,
                semantic_score=None,
                fused_score=1 / 61,
                retrieval_method="lexical_rrf",
                retrieval_warning="Semantic retrieval unavailable; lexical-only fallback used.",
            )
        ]


def test_rag_reports_lexical_only_fallback_without_claiming_hybrid():
    engine = FinAIHybridEngine(rag_retriever=LexicalOnlyRetriever())
    result = engine.process(user_text="What documents are required for KYC?")

    assert result["status"] == "RETRIEVED"
    assert result["rag"]["retrieval_method"] == "lexical_rrf"
    assert "lexical-only fallback" in result["rag"]["retrieval_warning"]
    assert result["rag"]["documents"][0]["retrieval_method"] == "lexical_rrf"
    assert result["rag"]["documents"][0]["temporal"]["freshness_state"] == "STALE"


def test_orchestrator_rag_omits_identity_for_http_sources():
    doc = RetrievedDocument(
        document_id=210524,
        title="HTTP-only fixture",
        source="fixture",
        date="2025-01-01",
        text="Local content from an insecure-link fixture.",
        url="http://example.org/fixture",
        lexical_score=1.0,
        semantic_score=None,
        fused_score=1 / 61,
        retrieval_method="lexical_rrf",
    )
    formatted = FinAIHybridEngine._format_rag_documents([doc])
    assert len(formatted) == 1
    assert formatted[0]["provenance"] is None
