"""API contract tests for the feature-flagged provenance scorer."""
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)
PATH = "/api/v1/research/provenance/rank"
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def payload():
    return {
        "now": NOW.isoformat(),
        "freshness_window_days": 180,
        "records": [
            {
                "content": "Current reference text",
                "source_uri": "https://example.org/current",
                "source_title": "Current reference",
                "retrieved_at": NOW.isoformat(),
                "reliability": 0.8,
                "excerpt": "Current reference text",
                "evidence_kind": "document",
            },
            {
                "content": "Older reference text",
                "source_uri": "https://example.org/older",
                "source_title": "Older reference",
                "retrieved_at": (NOW - timedelta(days=90)).isoformat(),
                "reliability": 0.8,
                "excerpt": "Older reference text",
                "evidence_kind": "document",
            },
        ],
    }


def test_provenance_rank_api_disabled_by_default_and_not_advertised(monkeypatch):
    monkeypatch.delenv("FINAI_ENABLE_PROVENANCE_RESEARCH", raising=False)
    response = client.post(PATH, json=payload())
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "FEATURE_DISABLED"
    assert "provenance_ranking" not in client.get("/api/v1/system/capabilities").json()["research_features"]


def test_provenance_rank_returns_deterministic_freshness_order(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_PROVENANCE_RESEARCH", "1")
    response = client.post(PATH, json=payload())
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "RANKED"
    assert body["input_count"] == 2
    assert body["unique_count"] == 2
    assert body["duplicates_removed"] == 0
    ranking = body["ranking"]
    assert ranking[0]["record"]["source_title"] == "Current reference"
    assert ranking[0]["score"] == 0.8
    assert ranking[1]["record"]["source_title"] == "Older reference"
    assert ranking[1]["score"] == 0.4
    assert "not calibrated source trust" in body["disclaimer"]
    assert "provenance_ranking" in client.get("/api/v1/system/capabilities").json()["research_features"]


def test_provenance_rank_deduplicates_identical_content_and_uri(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_PROVENANCE_RESEARCH", "true")
    data = payload()
    data["records"][1] = dict(data["records"][0])
    response = client.post(PATH, json=data)
    assert response.status_code == 200
    assert response.json()["unique_count"] == 1
    assert response.json()["duplicates_removed"] == 1


def test_provenance_rank_rejects_conflicting_duplicate_metadata(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_PROVENANCE_RESEARCH", "true")
    data = payload()
    data["records"][1] = dict(data["records"][0])
    data["records"][1]["source_title"] = "Conflicting title"
    response = client.post(PATH, json=data)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_EVIDENCE"


def test_provenance_rank_rejects_unsafe_urls_and_nonmatching_excerpts(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_PROVENANCE_RESEARCH", "yes")
    data = payload()
    data["records"][0]["source_uri"] = "https://localhost/source"
    assert client.post(PATH, json=data).status_code == 422
    data = payload()
    data["records"][0]["excerpt"] = "invented excerpt"
    assert client.post(PATH, json=data).status_code == 422


def test_provenance_rank_strict_schema_and_record_limit(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_PROVENANCE_RESEARCH", "1")
    data = payload()
    data["unknown"] = "reject"
    assert client.post(PATH, json=data).status_code == 422
    data = payload()
    data["records"] = data["records"] * 11
    assert client.post(PATH, json=data).status_code == 422


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-q"]))
