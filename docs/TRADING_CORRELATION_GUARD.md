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
