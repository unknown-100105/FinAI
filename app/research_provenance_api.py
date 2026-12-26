"""Feature-flagged API for research-only evidence provenance scoring."""
from __future__ import annotations

import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, FiniteFloat

from research.knowledge_substrate.provenance import EvidenceLedger, EvidenceRecord, rank_evidence, score_freshness, normalize_source_uri
from research.knowledge_substrate.temporal_validity import assess_temporal_evidence
from research.knowledge_substrate.sqlite_store import SQLiteEvidenceStore

router = APIRouter(prefix="/api/v1/research/provenance", tags=["research"])


def enabled() -> bool:
    return os.environ.get("FINAI_ENABLE_PROVENANCE_RESEARCH", "").strip().lower() in {"1", "true", "yes"}


class EvidenceInput(BaseModel):
    model_config = {"extra": "forbid"}
    content: str = Field(min_length=1, max_length=5_000)
    source_uri: str = Field(min_length=1, max_length=2_048)
    source_title: str = Field(min_length=1, max_length=200)
    retrieved_at: str = Field(min_length=1, max_length=64)
    reliability: FiniteFloat = Field(default=0.5, ge=0, le=1)
    excerpt: str | None = Field(default=None, max_length=2_000)
    evidence_kind: Literal["document", "dataset", "quote", "rule", "calculation"] = "document"


class ProvenanceRankRequest(BaseModel):
    model_config = {"extra": "forbid"}
    records: list[EvidenceInput] = Field(min_length=1, max_length=20)
    now: datetime | None = None
    freshness_window_days: FiniteFloat = Field(default=180.0, gt=0, le=3_650)

class ProvenanceStoreRequest(ProvenanceRankRequest):
    """Batch store request; shares the strict evidence input schema with ranking."""


def _store_path() -> Path:
    configured = os.environ.get("FINAI_PROVENANCE_DB_PATH", "").strip()
    if configured:
        return Path(configured).expanduser()
    return Path(__file__).resolve().parents[1] / "data" / "research_provenance.sqlite3"


def _evidence_records(payload: ProvenanceRankRequest, reference: datetime) -> list[EvidenceRecord]:
    return [
        EvidenceRecord.create(
            content=item.content, source_uri=item.source_uri, source_title=item.source_title,
            retrieved_at=item.retrieved_at, reliability=item.reliability, excerpt=item.excerpt,
            evidence_kind=item.evidence_kind, now=reference,
        )
        for item in payload.records
    ]


@router.post("/store")
def store_provenance(payload: ProvenanceStoreRequest) -> dict[str, Any]:
    if not enabled():
        raise HTTPException(status_code=404, detail={"code": "FEATURE_DISABLED", "feature": "provenance_store"})
    reference = payload.now or datetime.now(timezone.utc)
    try:
        records = _evidence_records(payload, reference)
        inserted = SQLiteEvidenceStore(_store_path()).add_many(
            [(record, item.content) for record, item in zip(records, payload.records)],
            now=reference,
        )
    except ValueError as exc:
        message = str(exc)
        conflict = "conflicting record" in message
        raise HTTPException(
            status_code=409 if conflict else 422,
            detail={"code": "EVIDENCE_CONFLICT" if conflict else "INVALID_EVIDENCE", "message": message},
        ) from None
    except sqlite3.Error:
        raise HTTPException(status_code=503, detail={"code": "PROVENANCE_STORAGE_UNAVAILABLE"}) from None
    unique_count = len({record.evidence_id for record in records})
    return {
        "status": "STORED" if inserted else "EXISTS",
        "input_count": len(payload.records), "unique_count": unique_count,
        "stored_count": inserted, "duplicates_removed": len(records) - unique_count,
        "records": [record.to_dict() for record in records], "storage": "local SQLite",
        "disclaimer": "Research-only local storage. Sources are not fetched or fact-checked; content is stored in plaintext on disk.",
    }


@router.get("/records")
def list_provenance_records(
    q: str = Query(default="", max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
    freshness_window_days: FiniteFloat = Query(default=180.0, gt=0, le=3_650),
) -> dict[str, Any]:
    if not enabled():
        raise HTTPException(status_code=404, detail={"code": "FEATURE_DISABLED", "feature": "provenance_store"})
    reference = datetime.now(timezone.utc)
    try:
        ranked = rank_evidence(
            SQLiteEvidenceStore(_store_path()).search(query=q, limit=limit),
            now=reference, freshness_window_days=freshness_window_days,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "INVALID_SEARCH", "message": str(exc)}) from None
    except sqlite3.Error:
        raise HTTPException(status_code=503, detail={"code": "PROVENANCE_STORAGE_UNAVAILABLE"}) from None
    return {
        "status": "LISTED", "query": q, "count": len(ranked), "limit": limit,
        "freshness_window_days": freshness_window_days,
        "records": [{"record": record.to_dict(), "score": score} for record, score in ranked],
        "disclaimer": "Freshness/reliability ranking is a research heuristic. Reliability values are assumptions, not calibrated source trust.",
    }


@router.get("/records/{evidence_id}")
def get_provenance_record(evidence_id: str) -> dict[str, Any]:
    if not enabled():
        raise HTTPException(status_code=404, detail={"code": "FEATURE_DISABLED", "feature": "provenance_store"})
    if not re.fullmatch(r"ev_[0-9a-f]{24}", evidence_id):
        raise HTTPException(status_code=404, detail={"code": "EVIDENCE_NOT_FOUND"})
    reference = datetime.now(timezone.utc)
    try:
        result = SQLiteEvidenceStore(_store_path()).get(evidence_id)
        if result is None:
            raise HTTPException(status_code=404, detail={"code": "EVIDENCE_NOT_FOUND"})
        record, content = result
        score = score_freshness(record, now=reference, freshness_window_days=180.0)
    except sqlite3.Error:
        raise HTTPException(status_code=503, detail={"code": "PROVENANCE_STORAGE_UNAVAILABLE"}) from None
    return {
        "status": "FOUND", "record": record.to_dict(), "content": content,
        "freshness_score": score,
        "disclaimer": "Stored source text is user-submitted. Hash integrity does not verify external factual accuracy.",
    }


@router.post("/rank")
def rank_provenance(payload: ProvenanceRankRequest) -> dict[str, Any]:
    if not enabled():
        raise HTTPException(status_code=404, detail={"code": "FEATURE_DISABLED", "feature": "provenance_ranking"})
    reference = payload.now or datetime.now(timezone.utc)
    try:
        records = [
            EvidenceRecord.create(
                content=item.content,
                source_uri=item.source_uri,
                source_title=item.source_title,
                retrieved_at=item.retrieved_at,
                reliability=item.reliability,
                excerpt=item.excerpt,
                evidence_kind=item.evidence_kind,
                now=reference,
            )
            for item in payload.records
        ]
        ledger = EvidenceLedger(records, now=reference)
        ranked = ledger.ranked(now=reference, freshness_window_days=payload.freshness_window_days)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail={"code": "INVALID_EVIDENCE", "message": str(exc)}) from None

    return {
        "status": "RANKED",
        "input_count": len(payload.records),
        "unique_count": len(ledger),
        "duplicates_removed": len(payload.records) - len(ledger),
        "freshness_window_days": payload.freshness_window_days,
        "ranking": [
            {"rank": index, "score": score, "record": record.to_dict()}
            for index, (record, score) in enumerate(ranked, start=1)
        ],
        "method": "assumed reliability multiplied by linear freshness decay",
        "disclaimer": (
            "Research-only heuristic. Reliability values are supplied assumptions, not calibrated source trust. "
            "This endpoint validates metadata and ranks submitted evidence; it does not fetch, verify, or fact-check sources."
        ),
    }

class TemporalEvidenceInput(BaseModel):
    model_config = {"extra": "forbid"}
    label: str = Field(min_length=1, max_length=120)
    source_uri: str | None = Field(default=None, max_length=2_048)
    published_at: str | None = Field(default=None, max_length=64)
    valid_from: str | None = Field(default=None, max_length=64)
    valid_until: str | None = Field(default=None, max_length=64)
    freshness_window_days: FiniteFloat = Field(default=180.0, gt=0, le=3_650)


class TemporalCheckRequest(BaseModel):
    model_config = {"extra": "forbid"}
    records: list[TemporalEvidenceInput] = Field(min_length=1, max_length=20)
    now: str | None = Field(default=None, max_length=64)


class ClaimCheckRequest(BaseModel):
    model_config = {"extra": "forbid"}
    claims: list[str] = Field(min_length=1, max_length=20)
    records: list[EvidenceInput] = Field(min_length=1, max_length=20)
    now: datetime | None = None


@router.post("/temporal-check")
def check_temporal_evidence(payload: TemporalCheckRequest) -> dict[str, Any]:
    """Assess publication age and explicit validity dates; never fetch source URLs."""
    if not enabled():
        raise HTTPException(
            status_code=404,
            detail={"code": "FEATURE_DISABLED", "feature": "provenance_temporal_check"},
        )
    reference = payload.now or datetime.now(timezone.utc)
    try:
        results = []
        for item in payload.records:
            source_uri = normalize_source_uri(item.source_uri) if item.source_uri else None
            assessment = assess_temporal_evidence(
                published_at=item.published_at,
                valid_from=item.valid_from,
                valid_until=item.valid_until,
                as_of=reference,
                freshness_window_days=item.freshness_window_days,
            )
            results.append({"label": item.label, "source_uri": source_uri, **assessment})
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "INVALID_TEMPORAL_EVIDENCE", "message": str(exc)},
        ) from None
    return {
        "status": "ASSESSED",
        "as_of": results[0]["as_of"],
        "count": len(results),
        "results": results,
        "method": "publication-age window heuristic plus explicit valid_from/valid_until comparison",
        "disclaimer": (
            "Temporal assessment only. Publication dates and validity windows are user supplied; "
            "the endpoint does not fetch sources, authenticate dates, or establish factual accuracy. "
            "Freshness scores are not trust or truth probabilities."
        ),
    }


@router.post("/check-claims")
def check_provenance_claims(payload: ClaimCheckRequest) -> dict[str, Any]:
    """Conservative lexical/numeric source matching. Research-only and keyless."""
    if not enabled():
        raise HTTPException(
            status_code=404,
            detail={"code": "FEATURE_DISABLED", "feature": "claim_check"},
        )
    from research.knowledge_substrate.claim_check import check_claims

    reference = payload.now or datetime.now(timezone.utc)
    try:
        if any(not claim.strip() or len(claim) > 500 for claim in payload.claims):
            raise ValueError("claims must be non-blank and at most 500 characters.")
        records = _evidence_records(
            ProvenanceRankRequest(records=payload.records, now=reference),
            reference,
        )
        ledger = EvidenceLedger(records, now=reference)
        checked = check_claims(payload.claims, ledger.snapshot())
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "INVALID_EVIDENCE", "message": str(exc)},
        ) from None
    return {
        **checked,
        "input_count": len(payload.records),
        "unique_evidence_count": len({record.evidence_id for record in records}),
    }
