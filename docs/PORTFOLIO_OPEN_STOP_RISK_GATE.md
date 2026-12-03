# Portfolio open-position stop-risk gate

The keyless Trading Intelligence risk-budget endpoint accepts an optional
`open_positions` snapshot. When supplied, FinAI calculates existing portfolio
stop-risk itself instead of trusting a caller-entered aggregate.

## Contract

`POST /api/v1/trading-intelligence/portfolio/risk-budget`

Each position includes `symbol`, `quantity`, `average_cost`, and optional
`stop_price` and `multiplier`. This aggregation currently models long
positions only. Multipliers and prices remain caller-supplied and must be
checked against trusted instrument metadata before production use.

## Safety behavior

- Every positive-quantity position must have a valid protective stop and multiplier.
- If every open position is protected, the computed aggregate replaces the legacy `open_risk_amount` input.
- If any open position lacks a stop or multiplier, the aggregate is unknown.
  FinAI returns `HALTED`, marks every candidate `NO_TRADE`, and allocates zero new risk.
- Duplicate symbols and malformed numeric inputs are rejected with HTTP 422.
- This is a research/paper sizing aid only; it never places broker orders.
  It excludes gaps, slippage, FX conversion, fees, taxes, short positions,
  liquidity and margin.

The endpoint consumes a supplied snapshot; it is not yet wired to read
protective stops from the persisted paper ledger. That requires stop metadata
to be stored and maintained as positions change.


## API response and validation contract

The request must provide exactly one usable source of existing exposure:
- `open_risk_amount` for a caller-calculated aggregate; or
- `open_positions` for server-side aggregation of the supplied snapshot.

When a position snapshot is supplied, the legacy aggregate is optional and ignored. The response includes the complete `open_stop_risk` audit object, including protected and unprotected symbols. If any open position is unprotected, the response is `HALTED`, `existing_open_risk` and `remaining_risk_budget` are null, and every candidate is `NO_TRADE`. If no snapshot is supplied, omission of `open_risk_amount` is a schema validation error.

The snapshot is still supplied by the API caller; it is not read from or reconciled with the persistent paper ledger. This avoids implying a ledger integration that does not yet exist.
