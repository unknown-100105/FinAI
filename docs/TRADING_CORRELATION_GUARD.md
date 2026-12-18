# Correlation guard for Trading Intelligence

## Delivered

The keyless Trading Intelligence API now exposes
`POST /api/v1/trading-intelligence/portfolio/correlation-guard`.

The endpoint accepts a symbol list, a caller-supplied correlation matrix and a
maximum absolute pairwise correlation. It returns `NO_TRADE` when any pair
exceeds the limit, including strongly negative correlations (which can still
represent material joint exposure or unstable hedge assumptions). Otherwise it
returns `SCREENED`.

## Fail-closed contract

- Symbols are normalized to uppercase and must be unique.
- Matrix dimensions must match the symbol list.
- Values must be finite and within [-1, 1].
- The matrix must be symmetric, have a unit diagonal and be positive semidefinite.
A tolerance of 1e-10 is used for floating-point semidefinite checks.
- Booleans, missing entries, malformed shapes and invalid limits are rejected. The API checks raw JSON values before Pydantic numeric coercion, so `true`/`false` cannot silently become `1.0`/`0.0` in matrix entries or the threshold.
- The result records that the matrix came from caller-supplied estimates and
  explicitly warns that screening is not a portfolio risk guarantee.

## Important limitations

This is a pairwise screening primitive, not a correlation estimator, covariance
optimizer, portfolio VaR engine or order-entry lock. It does not validate the
lookback window, point-in-time alignment, survivorship, sample size, market
regime, data provenance or stale inputs. A production caller must construct
the matrix from timestamp-aligned, point-in-time observations and must combine
this check with issuer/sector/asset-class exposure, stop-risk, margin and
atomic paper-order reservation. No live brokerage action is available here.

## Verification

Regression tests cover positive and negative high-correlation pairs,
diversified pairs, asymmetric and malformed matrices, non-finite/out-of-range
values, impossible non-PSD matrices, valid singular PSD matrices, duplicate
symbols, booleans, API response and schema dimension checks.
The tests are included in FinAI Core Validation. Exact-head Actions must pass
before this tranche is considered CI-verified.


## Historical return-estimator freshness contract (Dec 9)

`POST /api/v1/portfolio-risk/estimate-correlation` now accepts optional
`observed_at` and `max_data_age_seconds` (default 300 seconds; bounded to 24 hours).
Timezone-naive timestamps and timestamps more than 30 seconds in the future are
rejected. A timestamp older than the configured age is returned with
`freshness: STALE`; a recent timestamp is labelled
`RECENT_CALLER_ASSERTION`. If omitted, the response explicitly reports
`UNVERIFIED_TIMESTAMP_NOT_SUPPLIED`. The endpoint always reports
`orders_created: 0` and `live_execution: false`.

This is intentionally not feed authentication: a caller can lie about the
timestamp. Production ingestion must attach a server-observed timestamp and
authenticated source/sequence metadata. Stale or unverified estimates are
diagnostic outputs only and must not be treated as order authorization.
The new freshness tests are included in the Core Validation workflow; CI status
must be checked against the exact branch head before claiming verification.


## Correlation estimate freshness gate (Dec 12)

The risk-screening endpoint now accepts `observed_at` and `max_data_age_seconds` (default 300 seconds, maximum 24 hours). Missing timestamps return `NO_TRADE` with `CORRELATION_ESTIMATES_STALE_OR_UNVERIFIED`; stale timestamps and timestamps more than 30 seconds in the future also abstain. Naive or malformed timestamps are rejected. The response exposes freshness, age, timestamp, `orders_created: 0` and `live_execution: false`.

This is a fail-closed freshness check, not authenticated provenance: a caller can still forge a recent timestamp. Production ingestion must attach server-observed timestamps and trusted source/sequence metadata. It does not turn the supplied correlation matrix into a validated estimator and does not replace portfolio holdings integration, issuer/sector limits, or atomic risk reservation.

Regression coverage now includes missing, stale, future and timezone-naive observations, as well as boolean age rejection. Exact-head CI is required before this tranche is marked verified.


## Dec 12 follow-up — pair rows inherit aggregate abstention

A review of the response contract found that the aggregate response correctly returned
`NO_TRADE` for missing, stale or future correlation observations, but the nested
pair rows still carried their mathematical `WITHIN_LIMIT` decisions. Those rows
could be misread as independently actionable despite the aggregate freshness gate.

The API now changes every nested pair decision to `NO_TRADE` and attaches the
same `gate_reason` whenever freshness is not `FRESH`. Regression tests assert
both the aggregate and nested decisions for missing, stale and future observations.

This is still a screening response only: no orders are created and no live execution
is possible. A fresh caller timestamp remains forgeable and does not authenticate
the correlation source or estimation window.

The previous exact head `d6d67edc47e45a0ac97ee835312555058ab295de` had failing
Core Validation and Full Python Regression workflows; the available job summaries
showed failures in backend-keyless and full-python-suite, but did not expose failing
test names or tracebacks. The follow-up code/test commits trigger fresh exact-head
CI. Do not infer that this change fixes those earlier failures; inspect the new
workflow results and failure logs before claiming verification.
