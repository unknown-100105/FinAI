"""Unit tests for retrieval-date metadata and conservative fallback behavior."""
from datetime import datetime, timezone

import pytest

from rag.temporal_metadata import assess_document_temporal

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)


def test_fresh_date_metadata_has_unverified_identity():
    result = assess_document_temporal("2026-11-02", as_of=NOW, freshness_window_days=180)
    assert result["freshness_state"] == "FRESH"
    assert result["age_days"] == 30.5
    assert result["freshness_score"] == pytest.approx(0.830556, abs=1e-6)
    assert result["date_source"] == "corpus_metadata"
    assert result["date_verified"] is False
    assert result["validity_state"] == "UNSPECIFIED"
    assert result["warnings"] == []


def test_aging_date_is_warned_but_not_stale():
    result = assess_document_temporal("2026-07-20", as_of=NOW, freshness_window_days=180)
    assert result["freshness_state"] == "AGING"
    assert result["freshness_score"] == pytest.approx(0.247222, abs=1e-6)
    assert result["warnings"]


def test_stale_date_is_explicitly_warned():
    result = assess_document_temporal("2026-06-04", as_of=NOW, freshness_window_days=180)
    assert result["freshness_state"] == "STALE"
    assert result["freshness_score"] == 0
    assert "older than" in result["warnings"][0]


def test_future_date_is_not_scored_as_fresh():
    result = assess_document_temporal("2026-12-03", as_of=NOW)
    assert result["freshness_state"] == "FUTURE"
    assert result["freshness_score"] is None
    assert result["age_days"] == -0.5
    assert result["warnings"]


def test_missing_date_remains_unknown():
    result = assess_document_temporal("")
    assert result["freshness_state"] == "UNKNOWN"
    assert result["freshness_score"] is None
    assert result["age_days"] is None
    assert result["date_source"] == "missing"
    assert result["warnings"]


def test_malformed_date_remains_unknown_with_specific_warning():
    result = assess_document_temporal("not-a-date", as_of=NOW)
    assert result["freshness_state"] == "UNKNOWN"
    assert result["date_source"] == "corpus_metadata"
    assert "malformed" in result["warnings"][0]


def test_naive_reference_time_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        assess_document_temporal("2026-12-01", as_of=datetime(2026, 12, 2, 12))


@pytest.mark.parametrize("window", [0, -1, 3651, float("nan"), float("inf"), True])
def test_invalid_freshness_window_rejected(window):
    with pytest.raises(ValueError):
        assess_document_temporal("2026-12-01", as_of=NOW, freshness_window_days=window)


def test_custom_window_changes_assessment():
    result = assess_document_temporal("2026-11-02", as_of=NOW, freshness_window_days=60)
    assert result["freshness_state"] == "AGING"
    assert result["freshness_score"] == pytest.approx(0.491667, abs=1e-6)
