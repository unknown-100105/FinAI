"""Validated, deterministic provenance metadata for research evidence records.

This module is dependency-free and research-only. It does not fetch URLs, assert
that a source is trustworthy, or replace source review. It validates metadata,
content digests, and a transparent recency/reliability ranking heuristic.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import ipaddress
import math
import re
from typing import Iterable
from urllib.parse import parse_qsl, urlsplit, urlunsplit

MAX_CONTENT_BYTES = 2_000_000
MAX_TITLE_LENGTH = 200
MAX_EXCERPT_LENGTH = 2_000
MAX_FUTURE_SKEW_SECONDS = 300
KINDS = frozenset({"document", "dataset", "quote", "rule", "calculation"})
SENSITIVE_QUERY_KEYS = frozenset({"key", "api_key", "token", "access_token", "auth", "password", "secret", "signature", "session"})
DOMAIN_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def _utc_datetime(value: datetime | str, *, field: str) -> datetime:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError(f"{field} must be an ISO-8601 timestamp.") from None
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must include an explicit timezone.")
    return value.astimezone(timezone.utc)


def _stamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def normalize_source_uri(value: str) -> str:
    """Canonicalize HTTPS source URLs and reject unsafe/local or credential URLs."""
    if not isinstance(value, str) or not value.strip() or len(value) > 2_048:
        raise ValueError("source_uri must be a non-empty URL up to 2048 characters.")
    try:
        parsed = urlsplit(value.strip())
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ValueError("source_uri is malformed.") from None
    if parsed.scheme.lower() != "https" or not hostname:
        raise ValueError("source_uri must use HTTPS and include a host.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("source_uri must not contain embedded credentials.")
    if port not in (None, 443):
        raise ValueError("source_uri must use the default HTTPS port.")
    query_keys = {key.lower() for key, _ in parse_qsl(parsed.query, keep_blank_values=True)}
    if query_keys & SENSITIVE_QUERY_KEYS:
        raise ValueError("source_uri must not contain credential-like query parameters.")

    raw_host = hostname.rstrip(".").lower()
    try:
        address = ipaddress.ip_address(raw_host)
    except ValueError:
        try:
            host = raw_host.encode("idna").decode("ascii").lower()
        except UnicodeError:
            raise ValueError("source_uri host is invalid.") from None
        if host in {"localhost", "localhost.localdomain"} or host.endswith((".local", ".localhost", ".test", ".invalid")):
            raise ValueError("source_uri must point to a public source host.")
        labels = host.split(".")
        if len(labels) < 2 or any(not DOMAIN_LABEL.fullmatch(label) for label in labels):
            raise ValueError("source_uri host is invalid.")
        netloc = host
    else:
        if not address.is_global:
            raise ValueError("source_uri must not point to a non-public IP address.")
        host = address.compressed.lower()
        netloc = f"[{host}]" if address.version == 6 else host

    path = parsed.path or "/"
    return urlunsplit(("https", netloc, path, parsed.query, ""))


def _content_digest(content: str) -> str:
    if not isinstance(content, str):
        raise ValueError("content must be text.")
    raw = content.encode("utf-8")
    if not raw or len(raw) > MAX_CONTENT_BYTES:
        raise ValueError(f"content must be 1 to {MAX_CONTENT_BYTES} UTF-8 bytes.")
    return sha256(raw).hexdigest()


def _evidence_id(source_uri: str, digest: str) -> str:
    material = f"{source_uri}\n{digest}".encode("utf-8")
    return "ev_" + sha256(material).hexdigest()[:24]


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    source_uri: str
    source_title: str
    retrieved_at: str
    content_sha256: str
    excerpt: str
    reliability: float
    evidence_kind: str = "document"

    @classmethod
    def create(
        cls,
        *,
        content: str,
        source_uri: str,
        source_title: str,
        retrieved_at: datetime | str,
        reliability: float = 0.5,
        excerpt: str | None = None,
        evidence_kind: str = "document",
        now: datetime | str | None = None,
    ) -> "EvidenceRecord":
        uri = normalize_source_uri(source_uri)
        title = source_title.strip() if isinstance(source_title, str) else ""
        if not title or len(title) > MAX_TITLE_LENGTH:
            raise ValueError(f"source_title must be 1 to {MAX_TITLE_LENGTH} characters.")
        if isinstance(reliability, bool) or not isinstance(reliability, (int, float)) or not math.isfinite(reliability) or not 0 <= reliability <= 1:
            raise ValueError("reliability must be a finite number in [0, 1].")
        if not isinstance(evidence_kind, str) or evidence_kind not in KINDS:
            raise ValueError(f"evidence_kind must be one of: {', '.join(sorted(KINDS))}.")
        stamp = _utc_datetime(retrieved_at, field="retrieved_at")
        reference = _utc_datetime(now, field="now") if now is not None else datetime.now(timezone.utc)
        if (stamp - reference).total_seconds() > MAX_FUTURE_SKEW_SECONDS:
            raise ValueError("retrieved_at cannot be more than five minutes in the future.")
        digest = _content_digest(content)
        snippet = content[:MAX_EXCERPT_LENGTH] if excerpt is None else excerpt
        if not isinstance(snippet, str) or len(snippet) > MAX_EXCERPT_LENGTH:
            raise ValueError(f"excerpt must be text up to {MAX_EXCERPT_LENGTH} characters.")
        if snippet and snippet not in content:
            raise ValueError("excerpt must be an exact substring of the supplied content.")
        return cls(
            evidence_id=_evidence_id(uri, digest),
            source_uri=uri,
            source_title=title,
            retrieved_at=_stamp(stamp),
            content_sha256=digest,
            excerpt=snippet,
            reliability=float(reliability),
            evidence_kind=evidence_kind,
        )

    def verify_content(self, content: str) -> bool:
        """Return whether supplied text matches this record's SHA-256 digest."""
        try:
            return _content_digest(content) == self.content_sha256
        except (ValueError, UnicodeError):
            return False

    def validate_metadata(self, *, now: datetime | str | None = None) -> None:
        uri = normalize_source_uri(self.source_uri)
        if uri != self.source_uri:
            raise ValueError("source_uri is not canonical.")
        title = self.source_title
        if not isinstance(title, str) or not title.strip() or title != title.strip() or len(title) > MAX_TITLE_LENGTH:
            raise ValueError("source_title is invalid.")
        if not isinstance(self.excerpt, str) or len(self.excerpt) > MAX_EXCERPT_LENGTH:
            raise ValueError("excerpt is invalid.")
        if isinstance(self.reliability, bool) or not isinstance(self.reliability, (int, float)) or not math.isfinite(self.reliability) or not 0 <= self.reliability <= 1:
            raise ValueError("reliability is invalid.")
        if not isinstance(self.evidence_kind, str) or self.evidence_kind not in KINDS:
            raise ValueError("evidence_kind is invalid.")
        stamp = _utc_datetime(self.retrieved_at, field="retrieved_at")
        reference = _utc_datetime(now, field="now") if now is not None else datetime.now(timezone.utc)
        if (stamp - reference).total_seconds() > MAX_FUTURE_SKEW_SECONDS:
            raise ValueError("retrieved_at is too far in the future.")
        if not isinstance(self.content_sha256, str) or len(self.content_sha256) != 64 or any(c not in "0123456789abcdef" for c in self.content_sha256):
            raise ValueError("content_sha256 must be a lowercase SHA-256 hex digest.")
        if self.evidence_id != _evidence_id(uri, self.content_sha256):
            raise ValueError("evidence_id does not match source_uri and digest.")

    def to_dict(self) -> dict[str, str | float]:
        return {
            "evidence_id": self.evidence_id,
            "source_uri": self.source_uri,
            "source_title": self.source_title,
            "retrieved_at": self.retrieved_at,
            "content_sha256": self.content_sha256,
            "excerpt": self.excerpt,
            "reliability": self.reliability,
            "evidence_kind": self.evidence_kind,
        }

    @classmethod
    def from_dict(cls, value: dict, *, now: datetime | str | None = None) -> "EvidenceRecord":
        if not isinstance(value, dict):
            raise ValueError("record must be an object.")
        required = {"evidence_id", "source_uri", "source_title", "retrieved_at", "content_sha256", "excerpt", "reliability", "evidence_kind"}
        if set(value) != required:
            raise ValueError("record fields must exactly match the evidence schema.")
        record = cls(**value)
        record.validate_metadata(now=now)
        return record


def create_evidence_identity(
    *,
    content: str,
    source_uri: str,
    source_title: str,
    retrieved_at: datetime | str,
    now: datetime | str | None = None,
) -> dict[str, str | bool] | None:
    """Create a lightweight citation identity for a safe HTTPS excerpt.

    The identity is deterministic for canonical source URI + content hash.
    It is not a digital signature, source-authenticity proof, or factual check.
    Invalid/unsafe metadata returns None so retrieval can still be shown without
    claiming an evidence identity.
    """
    if not isinstance(source_uri, str) or not source_uri.lower().startswith("https://"):
        return None
    if not isinstance(content, str) or not content.strip():
        return None
    title = source_title.strip() if isinstance(source_title, str) else ""
    title = title[:MAX_TITLE_LENGTH] or "Retrieved excerpt"
    try:
        record = EvidenceRecord.create(
            content=content,
            source_uri=source_uri,
            source_title=title,
            retrieved_at=retrieved_at,
            reliability=0.5,
            evidence_kind="document",
            now=now,
        )
    except (ValueError, TypeError, UnicodeError):
        return None
    return {
        "evidence_id": record.evidence_id,
        "content_sha256": record.content_sha256,
        "retrieved_at": record.retrieved_at,
        "source_uri": record.source_uri,
        "identity_method": "sha256_source_uri_and_content",
        "external_source_verified": False,
        "disclaimer": "Content identity only; the external source and factual accuracy are not independently verified.",
    }


def score_freshness(record: EvidenceRecord, *, now: datetime | str, freshness_window_days: float = 180.0) -> float:
    """Reliability-weighted linear freshness score; transparent heuristic, not truth."""
    if isinstance(freshness_window_days, bool) or not isinstance(freshness_window_days, (int, float)) or not math.isfinite(freshness_window_days) or freshness_window_days <= 0:
        raise ValueError("freshness_window_days must be finite and positive.")
    record.validate_metadata(now=now)
    age_days = max(0.0, (_utc_datetime(now, field="now") - _utc_datetime(record.retrieved_at, field="retrieved_at")).total_seconds() / 86_400)
    freshness = max(0.0, 1.0 - age_days / freshness_window_days)
    return round(record.reliability * freshness, 12)


def rank_evidence(
    records: Iterable[EvidenceRecord],
    *,
    now: datetime | str,
    freshness_window_days: float = 180.0,
) -> list[tuple[EvidenceRecord, float]]:
    """Sort evidence by heuristic score descending with stable tie-breakers."""
    scored = [(record, score_freshness(record, now=now, freshness_window_days=freshness_window_days)) for record in records]
    return sorted(scored, key=lambda item: (-item[1], item[0].evidence_id))


class EvidenceLedger:
    """Small deterministic in-memory evidence registry for research evaluation."""

    def __init__(self, records: Iterable[EvidenceRecord] = (), *, now: datetime | str | None = None) -> None:
        self._records: dict[str, EvidenceRecord] = {}
        self._validation_now = now
        if now is not None:
            _utc_datetime(now, field="now")
        for record in records:
            self.add(record, now=now)

    def add(self, record: EvidenceRecord, *, now: datetime | str | None = None) -> None:
        record.validate_metadata(now=now if now is not None else self._validation_now)
        existing = self._records.get(record.evidence_id)
        if existing is not None and existing != record:
            raise ValueError("conflicting record for an existing evidence_id.")
        self._records[record.evidence_id] = record

    def get(self, evidence_id: str) -> EvidenceRecord | None:
        return self._records.get(evidence_id)

    def __len__(self) -> int:
        return len(self._records)

    def snapshot(self) -> list[dict[str, str | float]]:
        return [self._records[key].to_dict() for key in sorted(self._records)]

    def ranked(self, *, now: datetime | str, freshness_window_days: float = 180.0) -> list[tuple[EvidenceRecord, float]]:
        return rank_evidence(self._records.values(), now=now, freshness_window_days=freshness_window_days)
