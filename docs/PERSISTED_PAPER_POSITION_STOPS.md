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

A long stop must be positive and below the current fee-inclusive average cost. The paper ledger adds entry fees to cost basis, so stop-risk is `(fee-inclusive average cost - stop) × quantity`; for example, a 10-unit position bought at ₹100 with a 0.1% entry fee has a ₹100.10 average cost. A ₹95 stop therefore reports ₹51.00 of modeled price-to-stop risk, before gap/slippage/tax effects. Stops are
simulation metadata only; no broker order is placed and no exchange stop order
is guaranteed.

## Fail-closed behavior

If any positive-quantity open position has no stored stop, the aggregate risk
is `null`, `complete` is false, and the unprotected symbol list is returned.
Consumers must not treat missing stop risk as zero. When the persisted aggregate stop-risk budget is enabled, the ledger's BUY
transaction reads every open position, stop and multiplier under the same
SQLite `BEGIN IMMEDIATE` transaction that places the simulated order. Missing
or invalid stop-risk metadata blocks the BUY; projected aggregate risk above
the budget also blocks it. This prevents two concurrent paper BUYs from both
passing against the same stale risk snapshot. The standalone risk-budget
candidate API remains a separate advisory sizing path, not this transaction.

## Current limitations

- The paper ledger is long-only and this first stop table uses multiplier 1.
  Futures/options contract multipliers are not inferred.
- Stop risk uses the ledger's fee-inclusive average cost and stop distance. It does not model exit fees, gaps, slippage, taxes, FX, liquidity or stop execution failure; realized losses can be higher.
- This is not an exchange/broker protective order and does not protect a
  real account.
- This enforcement applies only when the local stop-risk budget is enabled.
  It models long-only positions and depends on caller-supplied multiplier
  metadata (default 1); it does not authenticate exchange specifications.
- Existing positions are unprotected until a user explicitly records a stop.

## Verification

The Core Validation workflow now includes direct ledger persistence/restart
tests and API tests for set, clear, invalid stops and unknown positions.
Exact-head GitHub Actions results must be checked before describing a code
change as CI-verified. The ledger's atomic BUY gate is covered by the paper
stop-risk budget regression suite.


## User-supplied contract multiplier

Paper positions can now store a positive contract multiplier through
`PUT /api/v1/paper-trading/positions/{symbol}/multiplier` with
`{"multiplier": 50}`. The value is persisted separately from the stop and
survives process restarts. Stop-risk reporting multiplies price distance,
quantity and this multiplier; positions without an explicit value retain the
backward-compatible multiplier of 1.

The multiplier is explicitly user-supplied metadata. FinAI does not yet verify
it against an exchange contract master, lot size, tick size, expiry, currency,
or settlement convention. The endpoint changes paper risk reporting only; it
does not alter order quantity, notional, margin, or submit any broker order.
A fully closed position clears both stop and multiplier metadata so a later
re-entry cannot inherit stale contract assumptions.


## Rounding convention

Each positive position's modeled stop-risk is rounded upward to the next INR paisa
using Decimal ROUND_CEILING before aggregation. Therefore the reported total is
exactly the sum of the displayed per-position amounts, and a positive sub-paisa
amount cannot silently display as ₹0.00. This is deliberately conservative and
may overstate very small amounts; it is a reporting convention, not a substitute
for gap, slippage, tax, FX or liquidity modeling.

## SQLite snapshot lifecycle hardening

The persisted stop-risk reader explicitly closes its SQLite connection in a `finally` block after reading the position/stop/multiplier snapshot. Python's `sqlite3.Connection` context manager handles transaction commit/rollback but does not itself close the connection. A regression test wraps the connection and asserts it is closed after the risk summary is returned. This does not change the risk formula or claim atomic BUY-order enforcement.

## Stop-budget overrun rollback regression

The atomic BUY regression suite also verifies the rejected-order transaction boundary:
a protected order whose projected stop risk exceeds the configured aggregate budget
must leave no order row, no position, and no cash-balance change. A subsequent
protected order whose stop distance fits the same budget must succeed. This checks
both rollback and retry behavior against the persistent SQLite ledger; it remains
paper-only and does not model gaps, execution slippage or broker-side order state.
