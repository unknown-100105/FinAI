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
