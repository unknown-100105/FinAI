import hashlib
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

import app.main as main


class FakeRetriever:
    def retrieve(self, query, top_k=5):
        assert query == "SIP returns"
        assert top_k == 3
        return [
            SimpleNamespace(
                document_id=42,
                title="SIP basics",
                source="local seed",
                date="",
                url="https://example.org/finance/sip",
                text="A SIP invests at regular intervals.",
                lexical_score=0.5,
                semantic_score=None,
                fused_score=1 / 61,
                retrieval_method="lexical_rrf",
                retrieval_warning="Semantic retrieval unavailable; lexical-only fallback used.",
            )
        ]


def test_knowledge_search_returns_evidence_and_fallback_metadata(monkeypatch):
    monkeypatch.setattr(main, "_get_knowledge_retriever", lambda: FakeRetriever())
    response = TestClient(main.app).post(
        "/api/v1/knowledge/search",
        json={"query": "SIP returns", "top_k": 3},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "RETRIEVED"
    assert body["retrieval_method"] == "lexical_rrf"
    assert body["evidence_count"] == 1
    assert body["documents"][0]["url"] == "https://example.org/finance/sip"
    temporal = body["documents"][0]["temporal"]
    assert temporal["freshness_state"] == "UNKNOWN"
    assert temporal["date_verified"] is False
    assert temporal["warnings"]
    provenance = body["documents"][0]["provenance"]
    assert provenance["evidence_id"].startswith("ev_")
    assert len(provenance["content_sha256"]) == 64
    assert provenance["content_sha256"] == hashlib.sha256(
        body["documents"][0]["text"].encode("utf-8")
    ).hexdigest()
    assert provenance["source_uri"] == "https://example.org/finance/sip"
    assert provenance["external_source_verified"] is False
    assert provenance["identity_method"] == "sha256_source_uri_and_content"
    assert "not independently verified" in provenance["disclaimer"]
    assert "lexical-only fallback" in body["retrieval_warning"]
    repeat = TestClient(main.app).post(
        "/api/v1/knowledge/search",
        json={"query": "SIP returns", "top_k": 3},
    ).json()["documents"][0]["provenance"]
    assert repeat["evidence_id"] == provenance["evidence_id"]
    assert repeat["content_sha256"] == provenance["content_sha256"]


def test_knowledge_search_returns_no_evidence_when_empty(monkeypatch):
    class EmptyRetriever:
        def retrieve(self, query, top_k=5):
            return []

    monkeypatch.setattr(main, "_get_knowledge_retriever", lambda: EmptyRetriever())
    response = TestClient(main.app).post(
        "/api/v1/knowledge/search",
        json={"query": "no matching term"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "NO_EVIDENCE"
    assert response.json()["retrieval_method"] == "no_results"


def test_knowledge_search_rejects_invalid_request():
    client = TestClient(main.app)
    assert client.post("/api/v1/knowledge/search", json={"query": "a"}).status_code == 422
    assert client.post("/api/v1/knowledge/search", json={"query": "valid query", "top_k": 11}).status_code == 422


def test_knowledge_search_reports_missing_optional_dependencies(monkeypatch):
    def unavailable():
        raise ImportError("optional FAISS not installed")

    monkeypatch.setattr(main, "_get_knowledge_retriever", unavailable)
    response = TestClient(main.app).post(
        "/api/v1/knowledge/search",
        json={"query": "SIP investment"},
    )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "RAG_UNAVAILABLE"


def test_knowledge_search_omits_provenance_for_non_https_source(monkeypatch):
    class UnsafeSourceRetriever:
        def retrieve(self, query, top_k=5):
            return [
                SimpleNamespace(
                    document_id=43,
                    title="Fixture",
                    source="local seed",
                    date="",
                    url="http://example.org/finance/sip",
                    text="An excerpt with an HTTP-only source.",
                    lexical_score=0.4,
                    semantic_score=None,
                    fused_score=1 / 61,
                    retrieval_method="lexical_rrf",
                    retrieval_warning=None,
                )
            ]

    monkeypatch.setattr(main, "_get_knowledge_retriever", lambda: UnsafeSourceRetriever())
    response = TestClient(main.app).post(
        "/api/v1/knowledge/search",
        json={"query": "SIP returns", "top_k": 3},
    )
    assert response.status_code == 200
    assert response.json()["documents"][0]["provenance"] is None

def test_knowledge_search_exposes_stale_and_fresh_date_metadata_without_reordering(monkeypatch):
    recent_date = (datetime.now(timezone.utc) - timedelta(days=2)).date().isoformat()

    class TemporalRetriever:
        def retrieve(self, query, top_k=5):
            return [
                SimpleNamespace(
                    document_id=100,
                    title="Old reference",
                    source="fixture",
                    date="2000-01-01",
                    url="https://example.org/old",
                    text="Old reference text.",
                    lexical_score=1.0,
                    semantic_score=None,
                    fused_score=0.02,
                    retrieval_method="lexical_rrf",
                    retrieval_warning=None,
                    temporal=None,
                ),
                SimpleNamespace(
                    document_id=101,
                    title="Recent reference",
                    source="fixture",
                    date=recent_date,
                    url="https://example.org/recent",
                    text="Recent reference text.",
                    lexical_score=0.5,
                    semantic_score=None,
                    fused_score=0.01,
                    retrieval_method="lexical_rrf",
                    retrieval_warning=None,
                    temporal=None,
                ),
            ]

    monkeypatch.setattr(main, "_get_knowledge_retriever", lambda: TemporalRetriever())
    response = TestClient(main.app).post(
        "/api/v1/knowledge/search",
        json={"query": "finance reference", "top_k": 3},
    )
    assert response.status_code == 200
    documents = response.json()["documents"]
    assert [document["document_id"] for document in documents] == [100, 101]
    assert documents[0]["temporal"]["freshness_state"] == "STALE"
    assert documents[0]["temporal"]["warnings"]
    assert documents[1]["temporal"]["freshness_state"] == "FRESH"
    assert 2 <= documents[1]["temporal"]["age_days"] < 3
    assert all(document["temporal"]["date_verified"] is False for document in documents)
