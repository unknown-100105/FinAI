# Atomic paper stop-risk budget

## Scope and safety

This feature enforces a persisted aggregate **INR stop-risk budget** on simulated BUY orders in the SQLite paper ledger. It does not place broker orders, validate exchange contract specifications, or model guaranteed stop execution. Live brokerage remains disabled.

## Configuration

- `PUT /api/v1/paper-trading/risk/stop-budget` with `{"max_open_stop_risk": 5000}` persists the account cap.
- A value of zero disables this specific gate.
- `GET /api/v1/paper-trading/risk/stop-budget` reports the configured cap, current known exposure, completeness and whether the account is within budget.
- `POST /api/v1/paper-trading/orders` accepts an optional `stop_price` on BUY orders. When the budget is enabled, a new position must provide its stop in the same order transaction. An existing position may use its already-persisted stop.

## Atomic enforcement

The ledger starts order placement with SQLite `BEGIN IMMEDIATE`. The position fill, optional protective stop, aggregate risk read and budget comparison occur before the transaction commits. SQLite serializes competing writers, so two concurrent paper BUYs cannot both spend the same remaining risk allowance.

The gate fails closed if any open position lacks a stop or multiplier, if persisted stop metadata is invalid, or if projected aggregate risk exceeds the configured cap. A rejected order rolls back the position, cash, order row, and stop changes together.

The protective stop is validated against the post-fill fee-inclusive average cost. The risk amount uses the existing conservative per-position upward-to-paise calculation and persisted multiplier (default 1). If a supplied client order ID is used, a supplied stop price is included in the idempotency fingerprint; requests without a stop preserve the legacy fingerprint format.

## Limitations

- Long paper positions only; short-side stop lifecycle is not supported by this ledger path.
- Contract multipliers remain user-supplied metadata, not exchange-verified specifications. Lot steps, tick sizes, margin, expiry and settlement are not inferred.
- Stop risk excludes gaps, slippage, liquidity, taxes, funding, FX conversion and stop execution failure.
- The existing paper ledger's simulated prices are not live market quotes. A budget cap is not a guarantee of realized loss.
- The budget is per local paper account and denominated in INR.

## Verification

Regression coverage is in:
- `tests/test_paper_stop_risk_budget.py`
- `tests/test_paper_stop_risk_budget_api.py`

Both files are included in the Core Validation workflow. CI status must be checked against the exact commit SHA; previous-head results do not verify later commits.


## Persisted sector ceiling in paper risk previews (Dec 7, 2026)

The `POST /api/v1/paper-trading/risk-budget/preview` path now reads the paper ledger's persisted concentration settings and current marked sector exposures before allocating candidates.

- When the sector ceiling is active, every proposed candidate must include a sector label. Missing labels fail closed with `CANDIDATE_SECTOR_REQUIRED`.
- Existing sector exposure is converted from the ledger's reported percentage back to the current ledger-equity amount and passed to the shared allocator. Multiple candidates in the same sector consume one shared allowance.
- If an existing sector is already above its configured ceiling, the preview abstains with `EXISTING_SECTOR_EXPOSURE_BREACH`.
- The response includes `persisted_sector_controls` so callers can inspect the source settings and classification coverage.
- Sector labels remain manually supplied metadata; this does not authenticate an instrument master, infer issuer/correlation exposure, or atomically reserve capacity for later orders. Preview remains non-binding and creates zero orders.
- Issuer ceilings continue to be enforced by the ledger's paper-order guard, but are not yet incorporated into the standalone multi-candidate preview allocator. This distinction is intentional and remains a follow-up.


## Persisted issuer ceiling in paper risk previews (Dec 7, 2026)

The preview now applies the paper ledger's persisted issuer cap as well as its sector cap.

- When the issuer ceiling is active, every candidate must carry an issuer label; missing labels fail closed with `CANDIDATE_ISSUER_REQUIRED`.
- Existing issuer exposure is read from the ledger's concentration snapshot. A pre-existing breach blocks the preview with `EXISTING_ISSUER_EXPOSURE_BREACH`.
- For a unique issuer candidate, the remaining issuer allowance is converted into a candidate-level notional percentage cap. This is combined with (never allowed to loosen) the request-wide and optional candidate-specific position caps by the deterministic allocator.
- Duplicate issuer candidates in one batch are rejected with `DUPLICATE_CANDIDATE_ISSUER` rather than being independently sized against the same remaining allowance. Submit one candidate per issuer per preview.
- Response includes `persisted_issuer_controls` with the ledger's issuer cap, current exposure and classification source.

Issuer labels remain user-supplied metadata, not exchange-verified legal-entity mappings. The preview is still non-binding, creates no orders, and does not reserve capacity atomically for a later order. The paper order path retains its own ledger transaction checks.


## Duplicate-instrument batch guard

The paper risk-preview endpoint normalizes candidate symbols (trim + uppercase)
and rejects a batch containing the same instrument more than once. This applies
even when sector/issuer ceilings are disabled. Without this guard, one instrument
could appear as multiple nominal candidates and independently consume a
per-position ceiling in the preview. The endpoint returns HTTP 409 with
`DUPLICATE_CANDIDATE_SYMBOL` and the normalized duplicate symbols.

This is a preview integrity guard only: previews do not reserve budget, create
orders, or make a later order atomic with the preview. The paper ledger remains
the authoritative enforcement point for its persisted order-entry controls.
