# Persisted paper-position protective stops

## What is implemented

The SQLite paper ledger now stores one optional protective stop per open symbol in
`paper_position_stops`. The stop metadata is persisted across process restarts and
is read with the open-position rows in one SQLite read transaction.

API:
- `PUT /api/v1/paper-trading/positions/{symbol}/stop` with
  `{"stop_price": 95.0}` sets a stop for an existing long paper position.
- `DELETE /api/v1/paper-trading/positions/{symbol}/stop` clears it.
- `GET /api/v1/paper-trading/risk/stop-summary` reports the ledger-derived
  aggregate.

A long stop must be positive and below the current average cost. Stops are
simulation metadata only; no broker order is placed and no exchange stop order
is guaranteed.

## Fail-closed behavior

If any positive-quantity open position has no stored stop, the aggregate risk
is `null`, `complete` is false, and the unprotected symbol list is returned.
Consumers must not treat missing stop risk as zero. The existing trading risk
budget API can consume a caller snapshot; this ledger API now provides the
authoritative local-paper-ledger source for a future server-side sizing
integration.

## Current limitations

- The paper ledger is long-only and this first stop table uses multiplier 1.
  Futures/options contract multipliers are not inferred.
- Stop risk is entry-to-stop distance only. Gaps, slippage, fees, taxes, FX,
  liquidity and stop execution failure can increase losses.
- This is not an exchange/broker protective order and does not protect a
  real account.
- The stop update and risk summary are separate HTTP operations; a future
  atomic order-placement gate must read stop risk inside the same write
  transaction that accepts a new simulated order.
- Existing positions are unprotected until a user explicitly records a stop.

## Verification

The Core Validation workflow now includes direct ledger persistence/restart
tests and API tests for set, clear, invalid stops and unknown positions.
Exact-head GitHub Actions results must be checked before describing this
change as CI-verified.
