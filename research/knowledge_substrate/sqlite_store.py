"""SQLite persistence for research evidence provenance records.

This store is local-only, dependency-free, and intentionally separate from the
production RAG ingestion pipeline. It never fetches source URLs.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Iterable

from .provenance import EvidenceRecord


class EvidenceStoreIntegrityError(sqlite3.DatabaseError):
    """Stored metadata or text no longer matches its original content digest."""


class SQLiteEvidenceStore:
    """Persist evidence records and content with atomic, idempotent writes."""

    def __init__(self, path: str | Path) -> None:
        raw = str(path).strip()
        if not raw or raw == ":memory:":
            raise ValueError("A durable filesystem path is required for evidence storage.")
        self.path = str(Path(raw).expanduser())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5.0)
        connection.execute("PRAGMA busy_timeout=5000")
        return connection

    def _initialize(self) -> None:
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS evidence_records (
                    evidence_id TEXT PRIMARY KEY,
                    record_json TEXT NOT NULL,
                    content TEXT NOT NULL,
                    source_title TEXT NOT NULL,
                    source_uri TEXT NOT NULL,
                    retrieved_at TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    evidence_kind TEXT NOT NULL,
                    reliability REAL NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_evidence_retrieved "
                "ON evidence_records(retrieved_at DESC, evidence_id ASC)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_evidence_source ON evidence_records(source_uri)"
            )
            connection.commit()
        finally:
            connection.close()

    def add_many(self, items: Iterable[tuple[EvidenceRecord, str]], *, now=None) -> int:
        """Add a batch atomically; identical IDs are idempotent, conflicts roll back."""
        prepared: list[tuple[EvidenceRecord, str, str]] = []
        for record, content in items:
            if not isinstance(record, EvidenceRecord):
                raise ValueError("record must be an EvidenceRecord.")
            record.validate_metadata(now=now)
            if not record.verify_content(content):
                raise ValueError("content does not match record digest.")
            if record.excerpt and record.excerpt not in content:
                raise ValueError("excerpt must be an exact substring of content.")
            encoded = json.dumps(record.to_dict(), sort_keys=True, separators=(",", ":"))
            prepared.append((record, content, encoded))
        if not prepared:
            return 0

        inserted = 0
        connection = self._connect()
        try:
            with connection:
                for record, content, encoded in prepared:
                    existing = connection.execute(
                        "SELECT record_json, content FROM evidence_records WHERE evidence_id = ?",
                        (record.evidence_id,),
                    ).fetchone()
                    if existing is not None:
                        if existing[0] == encoded and existing[1] == content:
                            continue
                        raise ValueError("conflicting record for an existing evidence_id.")
                    cursor = connection.execute(
                        """INSERT OR IGNORE INTO evidence_records
                        (evidence_id, record_json, content, source_title, source_uri,
                         retrieved_at, content_sha256, evidence_kind, reliability)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            record.evidence_id, encoded, content, record.source_title,
                            record.source_uri, record.retrieved_at, record.content_sha256,
                            record.evidence_kind, record.reliability,
                        ),
                    )
                    if cursor.rowcount:
                        inserted += 1
                    else:
                        winner = connection.execute(
                            "SELECT record_json, content FROM evidence_records WHERE evidence_id = ?",
                            (record.evidence_id,),
                        ).fetchone()
                        if winner is None or winner[0] != encoded or winner[1] != content:
                            raise ValueError("conflicting record for an existing evidence_id.")
            return inserted
        finally:
            connection.close()

    def add(self, record: EvidenceRecord, content: str, *, now=None) -> bool:
        """Store one record; return True only when a new row was inserted."""
        return self.add_many([(record, content)], now=now) == 1

    @staticmethod
    def _decode_verified(record_json: str, content: str) -> EvidenceRecord:
        try:
            record = EvidenceRecord.from_dict(json.loads(record_json))
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            raise EvidenceStoreIntegrityError("stored evidence metadata is invalid.") from exc
        if not record.verify_content(content):
            raise EvidenceStoreIntegrityError("stored content does not match its digest.")
        return record

    def search(self, *, query: str = "", limit: int = 20) -> list[EvidenceRecord]:
        """Search local stored titles, URLs, and text; verify hashes and bound results."""
        if not isinstance(query, str) or len(query) > 200:
            raise ValueError("query must be text up to 200 characters.")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer between 1 and 100.")
        clean = query.strip()
        connection = self._connect()
        try:
            if clean:
                rows = connection.execute(
                    """SELECT record_json, content FROM evidence_records
                    WHERE instr(lower(source_title), lower(?)) > 0
                       OR instr(lower(source_uri), lower(?)) > 0
                       OR instr(lower(content), lower(?)) > 0
                    ORDER BY retrieved_at DESC, evidence_id ASC LIMIT ?""",
                    (clean, clean, clean, limit),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT record_json, content FROM evidence_records "
                    "ORDER BY retrieved_at DESC, evidence_id ASC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [self._decode_verified(row[0], row[1]) for row in rows]
        finally:
            connection.close()

    def get(self, evidence_id: str) -> tuple[EvidenceRecord, str] | None:
        """Return a record and full stored content for an exact ID after hash verification."""
        if not isinstance(evidence_id, str) or not evidence_id or len(evidence_id) > 64:
            return None
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT record_json, content FROM evidence_records WHERE evidence_id = ?",
                (evidence_id,),
            ).fetchone()
            if row is None:
                return None
            return self._decode_verified(row[0], row[1]), row[1]
        finally:
            connection.close()

    def count(self) -> int:
        connection = self._connect()
        try:
            return int(connection.execute("SELECT COUNT(*) FROM evidence_records").fetchone()[0])
        finally:
            connection.close()
