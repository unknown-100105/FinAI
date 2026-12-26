# Fail-closed strategy suitability gate

The pure-Python `trading_intelligence.suitability_gate` module is a reusable
pre-trade research gate. It is deliberately separate from signal generation:
it does not estimate alpha, infer market data, authenticate a feed, or send an
order.

## Decision contract

A candidate is returned as `TRADE_CANDIDATE` only when all supplied checks pass.
Any missing/stale/future observation, missing declared metadata, unavailable
required event context, insufficient risk budget, or non-positive/too-small
net edge returns `NO_TRADE` with stable reason codes.

Costs are additive basis points supplied by the caller (fees, slippage and
other costs). Gross edge and every cost must use the same basis. The result is
not a calibrated probability or guarantee. The risk amounts must use a common
account-currency unit.

## Integration boundary

This first increment is a tested domain primitive, not yet wired into the
scanner endpoint or paper-order transaction. Callers must not treat
`TRADE_CANDIDATE` as live execution permission. Production integration must
derive timestamps and metadata from trusted server-side provider adapters,
include portfolio/sector/issuer/correlation exposure, and invoke the gate
inside the same serialized transaction that reserves paper risk.

## Validation

`tests/test_strategy_suitability_gate.py` covers a passing candidate and
abstention for missing/stale/future data, missing metadata, unavailable event
context, risk-budget breach, costs overwhelming edge, and minimum net edge.
No local run is claimed by the GitHub connector. Exact-head GitHub Actions
results are the verification source; CI status must be checked on the commit
being handed off.


## Dec 14 regression follow-up — arbitrage edge ratio bounds

The full Python regression suite exposed two extreme finite-price cases in the
shared two-venue depth evaluator: division could overflow to infinity or
underflow to zero before the existing finite-edge check. The evaluator now
validates the relative sell/buy price ratio as finite and strictly positive
before converting it to basis points. This is fail-closed arithmetic hardening;
normal market-price behavior is unchanged. Regression tests already cover
both extremes. Exact-head CI must pass before this fix is marked verified.


## Dec 14 — strict input validation hardening

The domain boundary now validates the evaluation clock even when the observation
is missing, rejects naive/non-datetime timestamps, rejects booleans and non-numeric
values in numeric fields (Python otherwise treats booleans as integers), requires
a string strategy ID, validates metadata as tuples of non-empty strings, and
requires actual boolean event-context flags. These checks prevent malformed
in-process callers from bypassing the documented fail-closed contract. Regression
coverage is in `tests/test_strategy_suitability_gate.py`. This remains a primitive;
scanner and serialized paper-order integration is still outstanding.


## Dec 14 — suitability gate exposed as an API

- Added `POST /api/v1/trading-intelligence/suitability/evaluate`, using server UTC evaluation time and the shared deterministic `evaluate_suitability` domain gate.
- The strict request schema rejects unknown fields, bounds costs/risk/age/metadata, normalizes strategy IDs and metadata labels, and requires timestamps to be timezone-aware when supplied.
- Response includes stable abstention reasons, net edge after caller-declared fees/slippage/other costs, and explicit `RESEARCH_ONLY`, `live_market_data=false`, `broker_execution=false` metadata. `TRADE_CANDIDATE` is not order authorization.
- Added API tests for pass, costs erasing edge, missing/stale timestamps, missing metadata, missing event context, risk breach and strict schema/timestamp validation; included the new tests in Core Validation.
- **Integration boundary:** edge, cost, risk, metadata and observation timestamp are still caller-supplied; the API does not authenticate data or infer expected returns. It is not yet atomically wired into scanner ranking or the paper-order transaction. Do not use it as live trade permission.
- Commits: API `6556d1f948ec103d7781c6fdebf5e4f585983973`; tests `49c9d607b48f6f3638cdfa60b7d1d1c59669a337`; Core workflow `d721e1e430b8e21994c54e85735241b3daafc651`.
- Exact-head CI is triggered by the workflow update; pending until the exact head's push and PR checks finish. No local execution or Windows runtime testing is claimed.


## Dec 19 — oversized-integer scanner validation

The scanner's shared numeric normalizer now catches `OverflowError` from converting Python's unbounded integers to float and returns the same bounded `ValueError` contract as other malformed numeric inputs. This closes a narrow API/domain consistency gap: a hostile or accidental very-large integer can no longer escape as an unhandled arithmetic exception before the scanner's validation response is formed.

Regression coverage passes an oversized integer as an expected-edge input. This is input-hardening only; it does not change suitability scores, infer edge, authenticate market observations or authorize orders. Exact-head CI is required before this change is marked verified.


## Dec 19 — atomic suitability-gated paper BUY path

A new POST `/api/v1/paper-trading/orders/suitability-gated` workflow accepts a required, strictly validated suitability evidence object and a required idempotency key. The ledger evaluates the shared fail-closed suitability primitive **after acquiring SQLite's `BEGIN IMMEDIATE` write transaction and before changing cash, positions, or orders**. The same transaction then applies the existing pause, notional, concentration, cash and persisted stop-risk controls before committing the simulated fill. A rejected suitability decision rolls the transaction back and leaves the ledger unchanged.

The idempotency fingerprint includes the canonical suitability payload, so a retry with changed edge, freshness, risk, confidence or event-context evidence conflicts instead of replaying a different intent. The existing manual paper-order endpoint remains available for explicit manual simulation and is not represented as a suitability-approved strategy order. The new path is still **paper-only**: observations and metadata are caller-supplied and unauthenticated; passing the gate does not prove a real edge, calibrate confidence, authorize a broker order, or validate venue contracts. Live brokerage remains disabled.
