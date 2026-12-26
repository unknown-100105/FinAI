"""Tests for dependency-free provenance validation and ranking."""
from datetime import datetime, timezone, timedelta
import unittest

from research.knowledge_substrate.provenance import EvidenceLedger, EvidenceRecord, normalize_source_uri, rank_evidence, score_freshness

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def record(content="Verified fixture", days=0, reliability=0.9, url="https://example.org/source", excerpt=None, title="Example reference"):
    return EvidenceRecord.create(
        content=content,
        source_uri=url,
        source_title=title,
        retrieved_at=NOW - timedelta(days=days),
        reliability=reliability,
        excerpt=excerpt,
        now=NOW,
    )


class ProvenanceTests(unittest.TestCase):
    def test_url_canonicalization_and_fragment_removed(self):
        self.assertEqual(normalize_source_uri("HTTPS://Example.ORG:443/a#section"), "https://example.org/a")

    def test_accepts_public_ipv6_with_brackets(self):
        self.assertEqual(normalize_source_uri("https://[2606:4700:4700::1111]/path"), "https://[2606:4700:4700::1111]/path")

    def test_rejects_non_https(self):
        with self.assertRaises(ValueError):
            normalize_source_uri("http://example.org")

    def test_rejects_embedded_credentials(self):
        with self.assertRaises(ValueError):
            normalize_source_uri("https://user:pass@example.org")

    def test_rejects_credential_like_query_keys(self):
        for key in ("api_key", "token", "signature", "password"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                normalize_source_uri(f"https://example.org/?{key}=secret")

    def test_rejects_local_hosts_and_nonpublic_ip(self):
        for url in ("https://localhost", "https://service.local", "https://127.0.0.1", "https://192.168.1.5"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_source_uri(url)

    def test_rejects_invalid_domain_labels(self):
        with self.assertRaises(ValueError):
            normalize_source_uri("https://bad host.example")

    def test_rejects_nonstandard_ports(self):
        with self.assertRaises(ValueError):
            normalize_source_uri("https://example.org:8443")

    def test_content_digest_verifies_and_detects_change(self):
        item = record()
        self.assertTrue(item.verify_content("Verified fixture"))
        self.assertFalse(item.verify_content("Modified fixture"))

    def test_idempotent_create_and_round_trip(self):
        item = record()
        restored = EvidenceRecord.from_dict(item.to_dict(), now=NOW)
        self.assertEqual(restored, item)
        self.assertEqual(record().evidence_id, item.evidence_id)

    def test_rejects_future_timestamp(self):
        with self.assertRaises(ValueError):
            EvidenceRecord.create(content="x", source_uri="https://example.org", source_title="Test", retrieved_at=NOW + timedelta(minutes=6), now=NOW)

    def test_rejects_invalid_reliability_and_kind(self):
        for reliability in (-0.1, 1.1, float("nan"), True):
            with self.subTest(reliability=reliability), self.assertRaises(ValueError):
                record(reliability=reliability)
        for kind in ("unknown", [], None):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                EvidenceRecord.create(content="x", source_uri="https://example.org", source_title="Test", retrieved_at=NOW, evidence_kind=kind, now=NOW)

    def test_rejects_large_content_and_excerpt(self):
        with self.assertRaises(ValueError):
            record(content="x" * (2_000_001))
        with self.assertRaises(ValueError):
            record(excerpt="x" * 2_001)
        with self.assertRaises(ValueError):
            record(excerpt="not in source content")

    def test_freshness_scoring(self):
        fresh = record(days=0, reliability=0.8)
        half = record(days=90, reliability=0.8, url="https://example.org/half")
        stale = record(days=200, reliability=0.8, url="https://example.org/stale")
        self.assertEqual(score_freshness(fresh, now=NOW), 0.8)
        self.assertEqual(score_freshness(half, now=NOW), 0.4)
        self.assertEqual(score_freshness(stale, now=NOW), 0.0)

    def test_rank_is_stable_and_reliability_weighted(self):
        low = record(days=0, reliability=0.2, url="https://example.org/low")
        high = record(days=0, reliability=0.95, url="https://example.org/high")
        older = record(days=30, reliability=0.95, url="https://example.org/older")
        ranked = rank_evidence([older, low, high], now=NOW)
        self.assertEqual(ranked[0][0], high)
        self.assertEqual(ranked[1][0], older)
        self.assertEqual(ranked[2][0], low)

    def test_ledger_deduplicates_identical_records_and_snapshots_stably(self):
        first = record()
        ledger = EvidenceLedger([first, first], now=NOW)
        self.assertEqual(len(ledger), 1)
        self.assertEqual(ledger.get(first.evidence_id), first)
        self.assertEqual(ledger.snapshot(), [first.to_dict()])
        self.assertEqual(ledger.ranked(now=NOW)[0][0], first)

    def test_ledger_rejects_conflicting_metadata_for_same_content_id(self):
        first = record(content="Same URL and content", title="Original title")
        conflicting = record(content="Same URL and content", title="Changed title")
        self.assertEqual(first.evidence_id, conflicting.evidence_id)
        ledger = EvidenceLedger([first], now=NOW)
        with self.assertRaises(ValueError):
            ledger.add(conflicting)

    def test_invalid_metadata_round_trip_rejected(self):
        item = record().to_dict()
        item["evidence_id"] = "ev_fake"
        with self.assertRaises(ValueError):
            EvidenceRecord.from_dict(item, now=NOW)


if __name__ == "__main__":
    unittest.main()
