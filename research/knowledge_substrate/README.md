# Knowledge Substrate — Provenance Candidate

This isolated package provides shared evidence metadata for research retrieval and
knowledge components. It is not connected to production RAG, finance decisions,
or policy routing.

## Capability

- Canonical HTTPS source URI validation; rejects credentials, credential-like
  query keys, non-public IPs, local hosts, invalid labels, and non-standard
  ports. Public IPv6 literals are normalized with brackets.
- Content SHA-256 integrity checks.
- Deterministic evidence IDs derived from canonical URI and content hash.
- Explicit retrieval timestamp and timezone validation.
- Future timestamp rejection (5-minute tolerance).
- Evidence kinds: document, dataset, quote, rule, calculation.
- Reliability input is bounded to [0, 1] and remains an assumption.
- Stable in-memory ledger and JSON-compatible snapshots; accepts an explicit
  frozen clock for deterministic fixtures.
- Transparent freshness scoring and stable ranking.

## Example

```python
from datetime import datetime, timezone
from research.knowledge_substrate import EvidenceRecord, EvidenceLedger

now = datetime.now(timezone.utc)
record = EvidenceRecord.create(
    content="Fixture excerpt used in a financial education test.",
    source_uri="https://example.org/finance/guide",
    source_title="Example guide",
    retrieved_at=now,
    reliability=0.8,
)
assert record.verify_content("Fixture excerpt used in a financial education test.")
ledger = EvidenceLedger([record], now=now)
print(ledger.snapshot())
```

## Ranking method

For evidence age (a), freshness window (W) and assumed reliability (r):

`score = r \times max(0, 1 - a/W)`

Defaults: 180 days. Scores are a deterministic prioritization heuristic only, not
a probability of truth, trustworthiness score, or calibration. Ranking tie-breaks
by evidence ID for reproducibility. No source is fetched or checked for actual
accuracy; metadata and digest validation are separate from external fact-checking.
Excerpts must be exact substrings of the content supplied at creation time, though
metadata-only imports cannot independently verify source excerpts.

## Run tests and benchmark

```bash
python -m unittest discover -s research/knowledge_substrate/tests -v
python -m research.knowledge_substrate.benchmark --cases 200 --seed 20261201
```

The test corpus is synthetic. Benchmark outputs are code/reproducibility checks,
not retrieval-quality claims.

## Limitations and next integration gate

- Opt-in local SQLite persistence is available through the research API; it is not connected to production RAG.
- Does not resolve conflicts across sources or detect duplicate claims.
- Reliability values are user-supplied; no domain-based trust calibration.
- No retrieval adapters or production citations are modified.
- Evidence records should be created at ingestion, stored with the retriever result,
  and propagated into generated answer claims before this is considered integration.

## Optional API experiment

The in-memory ranking candidate is exposed through a research-only API, disabled by default:

- Enable with `FINAI_ENABLE_PROVENANCE_RESEARCH=1`.
- Endpoint: `POST /api/v1/research/provenance/rank`.
- Capability is advertised as `provenance_ranking` only when enabled.
- Input accepts up to 20 records; content is capped at 5,000 characters per record and the request body is capped at 128 KiB before buffering.
- Records are created from submitted content and source metadata. Duplicate content/source pairs deduplicate; conflicting metadata for the same content-derived ID is rejected.
- The rank endpoint does not fetch URLs, verify external claims, or persist records. Separate store/search/detail endpoints provide local SQLite persistence but remain disconnected from the production RAG pipeline.

Example request:

```json
{
  "freshness_window_days": 180,
  "records": [
    {
      "content": "Reference text from an official public source.",
      "source_uri": "https://example.org/reference",
      "source_title": "Example reference",
      "retrieved_at": "2026-12-01T12:00:00Z",
      "reliability": 0.8,
      "evidence_kind": "document"
    }
  ]
}
```


