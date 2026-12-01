# Knowledge Substrate — Provenance Candidate

This package provides shared evidence metadata for research retrieval and knowledge components. Query-time content identities are now attached to the local Knowledge Search API, keyless chat RAG fallback, and orchestrator RAG results. It does not make finance decisions or change policy routing.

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

- Query-time identities are attached to retrieval results; they are not persisted automatically. Saving retrieved excerpts to the local SQLite ledger remains an explicit user action in the research panel.
- No source is fetched, authenticated, or fact-checked. HTTPS URL validation does not prove ownership or accuracy.
- The new claim-check API is a conservative lexical/numeric heuristic only; it does not provide semantic entailment or independently resolve factual conflicts. It reports source-level disagreement as CONFLICTING.
- Reliability values are user-supplied; no domain-based trust calibration.
- Future integration gate: ingestion-time identity persistence, claim-to-source alignment, citation validation, conflict handling, and source-quality calibration.

## Optional API experiment

The in-memory ranking candidate is exposed through a research-only API, disabled by default:

- Enable with `FINAI_ENABLE_PROVENANCE_RESEARCH=1`.
- Endpoint: `POST /api/v1/research/provenance/rank`.
- Capability is advertised as `provenance_ranking` only when enabled.
- Input accepts up to 20 records; content is capped at 5,000 characters per record and the request body is capped at 128 KiB before buffering.
- Records are created from submitted content and source metadata. Duplicate content/source pairs deduplicate; conflicting metadata for the same content-derived ID is rejected.
- The rank endpoint does not fetch URLs, verify external claims, or persist records. Separate store/search/detail endpoints provide local SQLite persistence; retrieved content can be saved manually from the Knowledge Search panel. Query-time RAG identities remain ephemeral and are not auto-saved.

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




## Claim-to-evidence checking candidate (Dec 1, 2026)

An opt-in endpoint now compares submitted natural-language claims against a small
set of submitted source excerpts. It checks token coverage, explicit numbers and
units, simple negation, and duplicate/conflicting evidence metadata. Verdicts are
**SUPPORTED**, **CONTRADICTED**, **CONFLICTING**, or **INSUFFICIENT**. Identical
source/content records are deduplicated; conflicting metadata for the same
identity is rejected.

- API: `POST /api/v1/research/provenance/check-claims`
- Feature flag: `FINAI_ENABLE_PROVENANCE_RESEARCH=1` (disabled by default)
- Input caps: 20 claims (each up to 500 characters) and 20 evidence records; each evidence record uses the
  existing bounded `EvidenceInput` schema; route body cap is 128 KiB.
- The endpoint performs no network fetches, LLM calls, or persistence.
- It does not support paraphrase entailment, temporal logic, table reasoning,
  or complete unit/currency conversion. Lexical matching may be misleading and
  a CONTRADICTED verdict is only a mismatch signal, not a proof of falsity.

A reviewer must open the linked sources and inspect the full context. This is a
research baseline; it is not integrated as a production RAG answer gate.

Implementation note: the checker evaluates source sentences individually, then reports when one record (or multiple records) contains both supporting and contradicting matches. The sentence snippets are returned for review. It is still heuristic and can produce false matches or misses.

## Temporal evidence assessment (keyless, opt-in)

The API POST /api/v1/research/provenance/temporal-check evaluates publication
freshness and explicit validity separately. Publication freshness is computed
only from the supplied published_at date, never from retrieval time. Freshness
states are FRESH (age <= half the window), AGING (age <= window), STALE
(age > window), FUTURE and UNKNOWN. Validity states are CURRENT,
NOT_YET_VALID, EXPIRED and UNSPECIFIED. Date-only values are UTC; date-only
valid_until is inclusive through the end of that day. Timestamps must carry an
explicit timezone.

The route shares the FINAI_ENABLE_PROVENANCE_RESEARCH=1 feature flag and is
available in the provenance research panel. It is keyless, does not fetch sources
and does not alter claim-check verdicts or production retrieval. The score is a
heuristic, not a truth or trust probability; submitted dates require independent
review.

## Retrieval integration: corpus freshness

Hybrid RAG and the Knowledge Search/chat paths now attach a `temporal` object
derived from each document's `date` metadata. The default 180-day window is
review-only: FRESH (<= half the window), AGING (<= full window), STALE,
FUTURE, or UNKNOWN. It also includes a linear decay score, date-source label,
unverified flag, and warnings. Seed documents with blank dates stay UNKNOWN.
No retrieval ranking/filtering change is made; this status is not legal validity,
source authenticity, or factual correctness. See the main README and
`docs/LOCAL_SETUP.md` for UI and test instructions.
