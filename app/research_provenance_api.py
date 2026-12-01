"""Feature-flagged API for research-only evidence provenance scoring."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, FiniteFloat

from research.knowledge_substrate.provenance import EvidenceLedger, EvidenceRecord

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
