"""Unit tests for temporal evidence freshness and validity windows."""
import unittest
from datetime import datetime, timezone

from research.knowledge_substrate.temporal_validity import assess_temporal_evidence

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


class TemporalValidityTests(unittest.TestCase):
    def test_recent_publication_is_fresh_with_transparent_score(self):
        result = assess_temporal_evidence(published_at="2026-11-21T12:00:00Z", as_of=NOW, freshness_window_days=100)
        self.assertEqual(result["freshness_state"], "FRESH")
        self.assertEqual(result["age_days"], 10.0)
        self.assertEqual(result["freshness_score"], 0.9)

    def test_aging_and_stale_thresholds(self):
        aging = assess_temporal_evidence(published_at="2026-08-03T12:00:00Z", as_of=NOW, freshness_window_days=180)
        stale = assess_temporal_evidence(published_at="2026-04-05T12:00:00Z", as_of=NOW, freshness_window_days=180)
        self.assertEqual(aging["freshness_state"], "AGING")
        self.assertEqual(stale["freshness_state"], "STALE")
        self.assertEqual(stale["freshness_score"], 0.0)

    def test_future_publication_is_not_scored(self):
        result = assess_temporal_evidence(published_at="2026-12-03T12:00:00Z", as_of=NOW)
        self.assertEqual(result["freshness_state"], "FUTURE")
        self.assertIsNone(result["freshness_score"])
        self.assertEqual(result["age_days"], -2.0)

    def test_missing_publication_is_unknown(self):
        result = assess_temporal_evidence(as_of=NOW)
        self.assertEqual(result["freshness_state"], "UNKNOWN")
        self.assertIsNone(result["age_days"])
        self.assertIsNone(result["freshness_score"])

    def test_future_valid_from_is_not_yet_valid(self):
        result = assess_temporal_evidence(valid_from="2026-12-10T00:00:00Z", valid_until="2026-12-20T00:00:00Z", as_of=NOW)
        self.assertEqual(result["validity_state"], "NOT_YET_VALID")

    def test_expired_validity_window(self):
        result = assess_temporal_evidence(valid_until="2026-11-30T00:00:00Z", as_of=NOW)
        self.assertEqual(result["validity_state"], "EXPIRED")

    def test_current_explicit_validity_window(self):
        result = assess_temporal_evidence(valid_from="2026-11-01", valid_until="2026-12-01", as_of="2026-12-01T20:00:00Z")
        self.assertEqual(result["validity_state"], "CURRENT")

    def test_date_only_valid_until_is_inclusive(self):
        result = assess_temporal_evidence(valid_until="2026-12-01", as_of="2026-12-01T23:59:00Z")
        self.assertEqual(result["validity_state"], "CURRENT")

    def test_undated_validity_is_unspecified(self):
        result = assess_temporal_evidence(as_of=NOW)
        self.assertEqual(result["validity_state"], "UNSPECIFIED")

    def test_reversed_validity_window_rejected(self):
        with self.assertRaises(ValueError):
            assess_temporal_evidence(valid_from="2026-12-02T00:00:00Z", valid_until="2026-12-01T00:00:00Z", as_of=NOW)

    def test_naive_timestamps_rejected(self):
        with self.assertRaises(ValueError):
            assess_temporal_evidence(published_at="2026-12-01T12:00:00", as_of=NOW)

    def test_invalid_freshness_windows_rejected(self):
        for value in (0, -1, float("nan"), float("inf"), 3651, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    assess_temporal_evidence(as_of=NOW, freshness_window_days=value)


if __name__ == "__main__":
    unittest.main()
