"""Temporal metadata for retrieved corpus documents.

The corpus date is treated as unverified document metadata. It is surfaced for
review, never used to silently reorder retrieval results or assert source validity.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from research.knowledge_substrate.temporal_validity import assess_temporal_evidence

DEFAULT_RAG_FRESHNESS_WINDOW_DAYS = 180


def assess_document_temporal(
    document_date: str | None,
    *,
    as_of: datetime | None = None,
    freshness_window_days: float = DEFAULT_RAG_FRESHNESS_WINDOW_DAYS,
) -> dict[str, Any]:
    """Return a review-only freshness assessment for a corpus document.

    Missing or malformed dates remain UNKNOWN. The date is never interpreted as
    verified publication time. No ranking adjustment is applied.
    """
    reference = as_of or datetime.now(timezone.utc)
    if reference.tzinfo is None or reference.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware.")

    raw_date = document_date.strip() if isinstance(document_date, str) else ""
    malformed = False
    try:
        result = assess_temporal_evidence(
            published_at=raw_date or None,
            as_of=reference,
            freshness_window_days=freshness_window_days,
        )
    except (ValueError, TypeError):
        malformed = bool(raw_date)
        result = assess_temporal_evidence(
            published_at=None,
            as_of=reference,
            freshness_window_days=freshness_window_days,
        )

    state = result["freshness_state"]
    warnings: list[str] = []
    if state == "UNKNOWN":
        warnings.append("Document date is missing; freshness cannot be assessed.")
    elif state == "FUTURE":
        warnings.append("Document date is in the future; verify the corpus metadata.")
    elif state == "STALE":
        warnings.append("Document date is older than the configured freshness window.")
    elif state == "AGING":
        warnings.append("Document date is approaching the configured freshness window.")
    if malformed:
        warnings[0] = "Document date is malformed; freshness cannot be assessed."

    return {
        "document_date": raw_date or None,
        "date_source": "corpus_metadata" if raw_date else "missing",
        "date_verified": False,
        "age_days": result["age_days"],
        "freshness_score": result["freshness_score"],
        "freshness_state": state,
        "freshness_window_days": result["freshness_window_days"],
        "validity_state": result["validity_state"],
        "valid_from": result["valid_from"],
        "valid_until": result["valid_until"],
        "warnings": warnings,
    }
