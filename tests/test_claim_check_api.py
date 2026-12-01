"""Tests for the conservative keyless provenance claim checker API."""
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import main
from app.research_provenance_api import router as provenance_router

test_app = FastAPI()
test_app.include_router(provenance_router)
client = TestClient(test_app)
capability_client = TestClient(main.app)
PATH = "/api/v1/research/provenance/check-claims"
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def record(content, url, title="Fixture"):
    return {
        "content": content,
        "source_uri": url,
        "source_title": title,
        "retrieved_at": NOW.isoformat(),
        "reliability": 0.8,
        "excerpt": content,
        "evidence_kind": "document",
    }


def payload(claims, *records):
    return {"now": NOW.isoformat(), "claims": claims, "records": list(records)}


def enable(monkeypatch):
    monkeypatch.setenv("FINAI_ENABLE_PROVENANCE_RESEARCH", "1")


def test_endpoint_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("FINAI_ENABLE_PROVENANCE_RESEARCH", raising=False)
    response = client.post(PATH, json=payload(["The rate is 8.5%"], record("The rate is 8.5%.", "https://example.org/a")))
    assert response.status_code == 404
    assert response.json()["detail"]["feature"] == "claim_check"


def test_numeric_claim_is_supported_with_matching_value_and_unit(monkeypatch):
    enable(monkeypatch)
    source = record("The annual interest rate is 8.5 percent for this loan.", "https://example.org/rate")
    response = client.post(PATH, json=payload(["The annual interest rate is 8.5%."], source))
    assert response.status_code == 200
    item = response.json()["claims"][0]
    assert item["verdict"] == "SUPPORTED"
    assert len(item["supporting_evidence"]) == 1
    assert item["supporting_evidence"][0]["evidence_id"].startswith("ev_")


def test_conflicting_numeric_claim_is_marked_contradicted(monkeypatch):
    enable(monkeypatch)
    source = record("The annual interest rate is 8.5 percent for this loan.", "https://example.org/rate")
    response = client.post(PATH, json=payload(["The annual interest rate is 9.5%."], source))
    assert response.status_code == 200
    item = response.json()["claims"][0]
    assert item["verdict"] == "CONTRADICTED"
    assert item["contradicting_evidence"][0]["lexical_coverage"] >= 0.6


def test_conflicting_sources_are_reported_not_hidden(monkeypatch):
    enable(monkeypatch)
    first = record("The annual interest rate is 8.5 percent.", "https://example.org/source-one", "Source one")
    second = record("The annual interest rate is 9.5 percent.", "https://example.org/source-two", "Source two")
    response = client.post(PATH, json=payload(["The annual interest rate is 8.5%."], first, second))
    assert response.status_code == 200
    item = response.json()["claims"][0]
    assert item["verdict"] == "CONFLICTING"
    assert len(item["supporting_evidence"]) == 1
    assert len(item["contradicting_evidence"]) == 1


def test_explicit_currency_mismatch_is_not_supported(monkeypatch):
    enable(monkeypatch)
    source = record("The account value is $10,000 USD.", "https://example.org/value")
    response = client.post(PATH, json=payload(["The account value is ₹10,000 INR."], source))
    assert response.status_code == 200
    assert response.json()["claims"][0]["verdict"] == "CONTRADICTED"


def test_missing_numeric_evidence_is_insufficient_not_false(monkeypatch):
    enable(monkeypatch)
    source = record("The annual rate is fixed for the loan term.", "https://example.org/terms")
    response = client.post(PATH, json=payload(["The annual rate is 8.5%."], source))
    assert response.status_code == 200
    assert response.json()["claims"][0]["verdict"] == "INSUFFICIENT"


def test_non_numeric_lexical_support_is_conservative(monkeypatch):
    enable(monkeypatch)
    source = record("An emergency fund protects against unexpected expenses.", "https://example.org/emergency")
    supported = client.post(PATH, json=payload(["An emergency fund protects against unexpected expenses."], source)).json()
    unsupported = client.post(PATH, json=payload(["The lender offers flexible investment choices."], source)).json()
    assert supported["claims"][0]["verdict"] == "SUPPORTED"
    assert unsupported["claims"][0]["verdict"] == "INSUFFICIENT"


def test_negation_conflict_is_detected(monkeypatch):
    enable(monkeypatch)
    source = record("Debt is present in the account.", "https://example.org/debt")
    response = client.post(PATH, json=payload(["No debt is present in the account."], source))
    assert response.status_code == 200
    assert response.json()["claims"][0]["verdict"] == "CONTRADICTED"


def test_unsafe_sources_and_strict_payloads_are_rejected(monkeypatch):
    enable(monkeypatch)
    bad_source = record("Annual rate is 8.5%.", "https://localhost/private")
    assert client.post(PATH, json=payload(["Annual rate is 8.5%."], bad_source)).status_code == 422
    good_source = record("Annual rate is 8.5%.", "https://example.org/public")
    bad = payload(["Annual rate is 8.5%."], good_source)
    bad["unexpected"] = "reject"
    assert client.post(PATH, json=bad).status_code == 422
    too_many = payload(["claim"] * 21, good_source)
    assert client.post(PATH, json=too_many).status_code == 422


def test_response_discloses_method_and_limitations(monkeypatch):
    enable(monkeypatch)
    source = record("Emergency funds protect against unexpected expenses.", "https://example.org/emergency")
    response = client.post(PATH, json=payload(["Emergency funds protect against unexpected expenses."], source))
    body = response.json()
    assert body["status"] == "CHECKED"
    assert "not natural-language entailment" in body["disclaimer"]
    assert body["unique_evidence_count"] == 1

def test_duplicate_evidence_is_deduplicated(monkeypatch):
    enable(monkeypatch)
    source = record("Emergency funds protect against unexpected expenses.", "https://example.org/emergency")
    response = client.post(PATH, json=payload(["Emergency funds protect against unexpected expenses."], source, dict(source)))
    assert response.status_code == 200
    body = response.json()
    assert body["input_count"] == 2
    assert body["unique_evidence_count"] == 1
    assert len(body["claims"][0]["evidence_checks"]) == 1


def test_conflicting_duplicate_metadata_is_rejected(monkeypatch):
    enable(monkeypatch)
    source = record("Emergency funds protect against unexpected expenses.", "https://example.org/emergency", "Original")
    conflicting = dict(source, source_title="Different metadata")
    response = client.post(PATH, json=payload(["Emergency funds protect against unexpected expenses."], source, conflicting))
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_EVIDENCE"


def test_blank_claim_is_rejected(monkeypatch):
    enable(monkeypatch)
    source = record("Evidence text.", "https://example.org/text")
    response = client.post(PATH, json=payload(["  "], source))
    assert response.status_code == 422

def test_missing_unit_is_ambiguous_not_supported_or_contradicted(monkeypatch):
    enable(monkeypatch)
    source = record("The annual interest rate is 8.5 for this loan.", "https://example.org/ambiguous")
    response = client.post(PATH, json=payload(["The annual interest rate is 8.5%."], source))
    assert response.status_code == 200
    assert response.json()["claims"][0]["verdict"] == "INSUFFICIENT"

def test_contradiction_in_another_sentence_is_not_missed(monkeypatch):
    enable(monkeypatch)
    source = record(
        "The interest rate is 9.5 percent. Another product has an interest rate of 8.5 percent.",
        "https://example.org/mixed-rates",
    )
    response = client.post(PATH, json=payload(["The interest rate is 8.5%."], source))
    assert response.status_code == 200
    item = response.json()["claims"][0]
    assert item["verdict"] == "CONFLICTING"
    assert len(item["supporting_evidence"]) == 1
    assert len(item["contradicting_evidence"]) == 1
    check = item["evidence_checks"][0]
    assert len(check["supporting_excerpts"]) == 1
    assert len(check["contradicting_excerpts"]) == 1

def test_currency_codes_after_amount_are_compared(monkeypatch):
    enable(monkeypatch)
    source = record("The account value is 10000 USD.", "https://example.org/suffix-currency")
    response = client.post(PATH, json=payload(["The account value is 10000 INR."], source))
    assert response.status_code == 200
    assert response.json()["claims"][0]["verdict"] == "CONTRADICTED"

def test_claim_text_length_is_bounded(monkeypatch):
    enable(monkeypatch)
    source = record("Evidence text.", "https://example.org/length")
    response = client.post(PATH, json=payload(["x" * 501], source))
    assert response.status_code == 422



TEMPORAL_PATH = "/api/v1/research/provenance/temporal-check"


def temporal_record(label, published_at=None, valid_from=None, valid_until=None, freshness_window_days=180, source_uri="https://example.org/evidence"):
    return {
        "label": label,
        "source_uri": source_uri,
        "published_at": published_at,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "freshness_window_days": freshness_window_days,
    }


def temporal_payload(records, now=NOW):
    return {"now": now.isoformat(), "records": records}


def test_temporal_endpoint_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("FINAI_ENABLE_PROVENANCE_RESEARCH", raising=False)
    response = client.post(TEMPORAL_PATH, json=temporal_payload([temporal_record("Example", NOW.isoformat())]))
    assert response.status_code == 404
    assert response.json()["detail"]["feature"] == "provenance_temporal_check"


def test_temporal_endpoint_assesses_fresh_aging_stale_future_and_unknown(monkeypatch):
    enable(monkeypatch)
    response = client.post(TEMPORAL_PATH, json=temporal_payload([
        temporal_record("Fresh", "2026-11-21T12:00:00Z", freshness_window_days=100),
        temporal_record("Aging", "2026-08-03T12:00:00Z", freshness_window_days=180),
        temporal_record("Stale", "2026-04-05T12:00:00Z", freshness_window_days=180),
        temporal_record("Future", "2026-12-03T12:00:00Z"),
        temporal_record("Undated"),
    ]))
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "ASSESSED"
    states = {item["label"]: item["freshness_state"] for item in result["results"]}
    assert states == {"Fresh": "FRESH", "Aging": "AGING", "Stale": "STALE", "Future": "FUTURE", "Undated": "UNKNOWN"}
    assert result["results"][0]["freshness_score"] == 0.9
    assert result["results"][2]["freshness_score"] == 0.0
    assert result["results"][3]["freshness_score"] is None


def test_temporal_endpoint_separates_validity_from_freshness(monkeypatch):
    enable(monkeypatch)
    response = client.post(TEMPORAL_PATH, json=temporal_payload([
        temporal_record("Current", valid_from="2026-11-01", valid_until="2026-12-01"),
        temporal_record("Not yet", valid_from="2026-12-10T00:00:00Z", valid_until="2026-12-20T00:00:00Z"),
        temporal_record("Expired", valid_until="2026-11-30T00:00:00Z"),
        temporal_record("Unspecified"),
    ], now=datetime(2026, 12, 1, 20, 0, tzinfo=timezone.utc)))
    assert response.status_code == 200
    result = {item["label"]: item["validity_state"] for item in response.json()["results"]}
    assert result == {"Current": "CURRENT", "Not yet": "NOT_YET_VALID", "Expired": "EXPIRED", "Unspecified": "UNSPECIFIED"}


def test_temporal_endpoint_rejects_naive_timestamps_and_reversed_dates(monkeypatch):
    enable(monkeypatch)
    naive = temporal_payload([temporal_record("Naive", "2026-12-01T12:00:00")])
    assert client.post(TEMPORAL_PATH, json=naive).status_code == 422
    reversed = temporal_payload([temporal_record("Reversed", valid_from="2026-12-02T00:00:00Z", valid_until="2026-12-01T00:00:00Z")])
    response = client.post(TEMPORAL_PATH, json=reversed)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_TEMPORAL_EVIDENCE"


def test_temporal_endpoint_rejects_unsafe_source_and_unknown_fields(monkeypatch):
    enable(monkeypatch)
    unsafe = temporal_payload([temporal_record("Unsafe", NOW.isoformat(), source_uri="https://localhost/private")])
    assert client.post(TEMPORAL_PATH, json=unsafe).status_code == 422
    extra = temporal_payload([dict(temporal_record("Extra"), surprise="reject")])
    assert client.post(TEMPORAL_PATH, json=extra).status_code == 422
    empty = temporal_payload([])
    assert client.post(TEMPORAL_PATH, json=empty).status_code == 422
