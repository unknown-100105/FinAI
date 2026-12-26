"""SQLite evidence store tests using a temporary database."""
from datetime import datetime, timezone
import sqlite3
import tempfile
import unittest
from pathlib import Path

from research.knowledge_substrate.provenance import EvidenceRecord
from research.knowledge_substrate.sqlite_store import EvidenceStoreIntegrityError, SQLiteEvidenceStore

NOW = datetime.now(timezone.utc)


def make_record(content, *, uri, title="Fixture", excerpt=None):
    return EvidenceRecord.create(
        content=content, source_uri=uri, source_title=title, retrieved_at=NOW,
        reliability=0.8, excerpt=excerpt, now=NOW,
    )


class SQLiteEvidenceStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "evidence.sqlite3"
        self.store = SQLiteEvidenceStore(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def test_persistence_and_idempotent_insert(self):
        content = "Emergency fund should cover unexpected costs."
        record = make_record(content, uri="https://example.org/emergency")
        self.assertTrue(self.store.add(record, content, now=NOW))
        self.assertFalse(self.store.add(record, content, now=NOW))
        reopened = SQLiteEvidenceStore(self.db)
        self.assertEqual(reopened.count(), 1)
        self.assertEqual(reopened.get(record.evidence_id), (record, content))

    def test_search_by_title_source_and_content_and_limit(self):
        records = [
            make_record("Retirement basics", uri="https://example.org/retire", title="Retirement guide"),
            make_record("Emergency fund basics", uri="https://example.org/emergency", title="Savings guide"),
            make_record("SIP basics", uri="https://example.org/sip", title="Investment guide"),
        ]
        self.store.add_many([(r, r.excerpt) for r in records], now=NOW)
        self.assertEqual([r.source_title for r in self.store.search(query="emergency")], ["Savings guide"])
        self.assertEqual(len(self.store.search(limit=2)), 2)
        self.assertEqual(len(self.store.search(query="guide", limit=2)), 2)

    def test_rejects_content_digest_mismatch(self):
        record = make_record("Original", uri="https://example.org/hash")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.store.add(record, "Modified", now=NOW)
        self.assertEqual(self.store.count(), 0)

    def test_excerpt_validation_happens_before_storage(self):
        with self.assertRaisesRegex(ValueError, "excerpt"):
            make_record("Original text", uri="https://example.org/excerpt", excerpt="invented")
        self.assertEqual(self.store.count(), 0)

    def test_conflicting_metadata_for_same_id_is_rejected(self):
        content = "Same content at same URL"
        first = make_record(content, uri="https://example.org/conflict", title="First title")
        second = make_record(content, uri="https://example.org/conflict", title="Changed title")
        self.assertEqual(first.evidence_id, second.evidence_id)
        self.store.add(first, content, now=NOW)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.store.add(second, content, now=NOW)
        self.assertEqual(self.store.count(), 1)

    def test_batch_conflict_rolls_back_all_rows(self):
        content = "Same content at same URL"
        first = make_record(content, uri="https://example.org/atomic", title="First title")
        second = make_record(content, uri="https://example.org/atomic", title="Changed title")
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.store.add_many([(first, content), (second, content)], now=NOW)
        self.assertEqual(self.store.count(), 0)

    def test_identical_duplicate_inside_batch_inserted_once(self):
        content = "Duplicate fixture"
        record = make_record(content, uri="https://example.org/duplicate")
        self.assertEqual(self.store.add_many([(record, content), (record, content)], now=NOW), 1)
        self.assertEqual(self.store.count(), 1)

    def test_detects_database_content_tampering(self):
        content = "Integrity fixture"
        record = make_record(content, uri="https://example.org/tamper")
        self.store.add(record, content, now=NOW)
        connection = sqlite3.connect(self.db)
        try:
            connection.execute("UPDATE evidence_records SET content = ? WHERE evidence_id = ?", ("Tampered", record.evidence_id))
            connection.commit()
        finally:
            connection.close()
        with self.assertRaises(EvidenceStoreIntegrityError):
            self.store.get(record.evidence_id)
        with self.assertRaises(EvidenceStoreIntegrityError):
            self.store.search(query="Tampered")

    def test_path_and_query_limits(self):
        with self.assertRaises(ValueError):
            SQLiteEvidenceStore(":memory:")
        with self.assertRaises(ValueError):
            self.store.search(query="x" * 201)
        with self.assertRaises(ValueError):
            self.store.search(limit=101)


if __name__ == "__main__":
    unittest.main()
