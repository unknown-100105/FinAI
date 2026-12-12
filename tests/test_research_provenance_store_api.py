"""Contract tests for opt-in SQLite-backed evidence storage."""
from datetime import datetime, timezone
from hashlib import sha256
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)
STORE_PATH = "/api/v1/research/provenance/store"
LIST_PATH = "/api/v1/research/provenance/records"


def evidence(content, uri, title="Test source"):
    return {
        "content": content, "source_uri": uri, "source_title": title,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "reliability": 0.7, "excerpt": content[:80], "evidence_kind": "document",
    }


def payload(*records):
    return {"records": list(records)}


def configure(monkeypatch, tmp_path):
    monkeypatch.setenv("FINAI_ENABLE_PROVENANCE_RESEARCH", "1")
    monkeypatch.setenv("FINAI_PROVENANCE_DB_PATH", str(tmp_path / "ledger.sqlite3"))


def test_store_feature_disabled_by_default(monkeypatch, tmp_path):
    monkeypatch.delenv("FINAI_ENABLE_PROVENANCE_RESEARCH", raising=False)
    monkeypatch.setenv("FINAI_PROVENANCE_DB_PATH", str(tmp_path / "ledger.sqlite3"))
    assert client.post(STORE_PATH, json=payload(evidence("fixture", "https://example.org/disabled"))).status_code == 404
    assert client.get(LIST_PATH).status_code == 404
    assert "provenance_store" not in client.get("/api/v1/system/capabilities").json()["research_features"]


def test_store_list_search_detail_and_persistence(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    first = evidence("Emergency fund supports unexpected expenses.", "https://example.org/emergency", "Emergency funds")
    second = evidence("SIP is a recurring investment method.", "https://example.org/sip", "SIP reference")
    response = client.post(STORE_PATH, json=payload(first, second))
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "STORED"
    assert body["input_count"] == 2 and body["unique_count"] == 2 and body["stored_count"] == 2
    assert "provenance_store" in client.get("/api/v1/system/capabilities").json()["research_features"]

    found = client.get(LIST_PATH, params={"q": "emergency", "limit": 10}).json()
    assert found["count"] == 1
    record = found["records"][0]["record"]
    assert record["source_title"] == "Emergency funds"
    detail = client.get(f"{LIST_PATH}/{record['evidence_id']}")
    assert detail.status_code == 200
    assert detail.json()["content"] == first["content"]
    assert detail.json()["record"]["content_sha256"] == sha256(first["content"].encode()).hexdigest()


def test_store_duplicate_is_idempotent(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    item = evidence("Repeatable content", "https://example.org/repeat")
    first = client.post(STORE_PATH, json=payload(item)).json()
    again = client.post(STORE_PATH, json=payload(item)).json()
    assert first["stored_count"] == 1
    assert again["status"] == "EXISTS" and again["stored_count"] == 0
    assert again["unique_count"] == 1


def test_existing_record_conflict_returns_409(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    item = evidence("Same content", "https://example.org/conflict", "Original")
    assert client.post(STORE_PATH, json=payload(item)).status_code == 200
    response = client.post(STORE_PATH, json=payload(dict(item, source_title="Conflicting metadata")))
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "EVIDENCE_CONFLICT"


def test_conflicting_batch_is_atomic(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    item = evidence("Same content in batch", "https://example.org/atomic", "Original")
    conflict = dict(item, source_title="Conflicting title")
    response = client.post(STORE_PATH, json=payload(item, conflict))
    assert response.status_code == 409
    assert client.get(LIST_PATH).json()["count"] == 0


def test_missing_and_invalid_detail_ids_return_404(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    assert client.get(f"{LIST_PATH}/ev_000000000000000000000000").status_code == 404
    assert client.get(f"{LIST_PATH}/not-an-id").status_code == 404


def test_search_query_and_limit_validation(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    assert client.get(LIST_PATH, params={"q": "x" * 201}).status_code == 422
    assert client.get(LIST_PATH, params={"limit": 101}).status_code == 422


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-q"]))
