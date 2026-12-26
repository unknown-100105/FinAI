# Portfolio open-position stop-risk gate

FinAI now has two deliberately separate controls:

1. **Ledger-derived risk preview** — `POST /api/v1/paper-trading/risk-budget/preview` reads open positions, protective stops, multipliers, drawdown state and concentration controls from the local paper ledger before sizing candidate ideas. It returns `preview_only: true` and `orders_created: 0`. It is an advisory sizing preview, not an order reservation.
2. **Atomic paper-order stop-risk ceiling** — `PUT /api/v1/paper-trading/risk/stop-budget` configures a persisted INR ceiling that is enforced inside the same SQLite `BEGIN IMMEDIATE` transaction as a simulated BUY. The gate evaluates the post-fill position set, including the proposed position and its stop metadata, before inserting the order. If any open position is unprotected or projected aggregate stop risk exceeds the ceiling, the complete transaction rolls back.

## Ledger-derived preview contract

`POST /api/v1/paper-trading/risk-budget/preview`

Each candidate includes symbol, entry/stop, expected edge, estimated costs and confidence; optional spread, sector/issuer and stop-execution-cost fields tighten the screening. Existing open risk is never trusted from the caller: the route derives it from persisted positions, stops and multipliers. The legacy `open_risk_amount` field is accepted only as a compatibility assertion and a mismatch is rejected.

The preview blocks when any existing long position lacks a valid persisted stop or multiplier, when configured concentration controls cannot be evaluated, or when drawdown/kill-switch state is active. Sector and issuer classifications are user-supplied labels, not authenticated instrument-master data. This allocator is not a reservation: multiple previews can become stale before an order is placed.

## Atomic order gate

When the persisted stop-risk budget is greater than zero:

- A BUY first updates the in-transaction simulated position and proposed stop metadata.
- The ledger then recomputes aggregate stop risk from the resulting open-position rows while holding the SQLite write reservation.
- Every positive-quantity position must have a valid stop and multiplier. Unknown risk rejects the BUY.
- Projected aggregate stop risk above the configured INR budget rejects the BUY before the order row commits.
- Any rejection rolls back cash, position, stop and order mutations.
- Closing SELLs remain available to reduce risk; a risk-reducing close is not blocked merely because the account has an unprotected legacy position.
- The order idempotency check occurs before new risk evaluation so an identical committed request can be safely replayed without duplicating exposure.

Regression coverage includes an existing INR 5 stop-risk position plus a proposed INR 3 position against a INR 7 budget (rejected with no mutation), plus a stop-widening attempt that would exceed the active budget (rejected with the previous stop preserved).

## Boundaries

The hard order gate is specifically a **long-only paper stop-risk** control. It does not turn the preview's full portfolio allocation into a reserved allocation token, and it does not enforce forecast edge/confidence as an order policy. It excludes gap risk, slippage beyond explicitly modeled stop execution cost, FX conversion, fees/taxes on stop exits, borrow, short positions, options Greeks, margin and liquidity. User-entered stop and multiplier metadata are not authenticated venue terms. Simulated marks are not live prices. No broker order is sent.

Live brokerage remains disabled. Treat the ledger as a local educational simulator, not a production risk engine.


## Entry-cost treatment in paper stop-risk regression fixtures

Simulated BUY fees are capitalized into the position average cost by the ledger. The stop-risk gate therefore uses fee-inclusive average cost: a 1-unit fill at INR 100 with the default 0.1% fee has average cost INR 100.10. A stop at INR 95 consequently produces INR 5.10 estimated stop risk; a stop at INR 98 produces INR 2.10. Tests must assert these persisted ledger semantics rather than a fee-exclusive hypothetical basis. This is still a simplified long-only paper estimate; exit fees, taxes, gap/slippage, FX, margin and liquidity remain excluded.
