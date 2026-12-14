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
