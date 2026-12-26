# Paper-ledger stop-risk aggregation

## Purpose
The paper-trading ledger computes aggregate stop-risk for persisted open long positions:

`SUM(CEILING_TO_PAISE((average_cost - stop_price) * quantity * multiplier))`

The helper in `paper_trading/stop_risk.py` uses Decimal arithmetic. Positive per-position risk rounds upward to the next INR paisa.

## Fail-closed behavior
- An open position without a persisted stop or multiplier makes the aggregate **unknown**.
- Unknown is represented by `complete=false` and `total_stop_risk=null`; it is never coerced to zero or used to grant new risk capacity.
- Flat positions do not require stop metadata.
- Duplicate symbols, non-finite values, non-positive multipliers, and long stops at/above average cost are rejected.
- Persisted symbols and numeric fields are bounded and validated before aggregation.

## Paper BUY enforcement and transaction boundary
When the persisted stop-risk budget is enabled, `PaperTradingLedger.place_order(..., side="BUY")`:
1. Opens a SQLite `BEGIN IMMEDIATE` transaction.
2. Applies the candidate fill, position average-cost update and optional protective-stop metadata inside that transaction.
3. Reads every open position, persisted stop and contract multiplier using the same transaction connection.
4. Rejects the BUY if any open risk is unknown or if projected aggregate stop-risk exceeds the configured INR budget.
5. Commits the order, cash, position and stop rows together only after the risk check succeeds.

A rejection rolls back all tentative account, position, stop and order writes. The SQLite write reservation prevents concurrent BUYs from spending the same remaining budget. The regression suite includes a cross-thread concurrency case and `tests/test_paper_stop_risk_atomic_rollback.py`, which inspects SQLite directly to prove cash, position, stop, order and idempotency rows are unchanged after an over-budget rejection.

The budget is disabled when configured to zero. Enabling it against legacy unprotected open positions does not make them safe: new BUYs remain blocked until every open position has valid stop metadata. Risk-reducing SELLs remain available under the separate persistent drawdown pause policy.

## Multiplier integrity
A contract multiplier is user-supplied metadata and directly scales the displayed risk estimate. While the aggregate stop-risk budget is active, lowering a multiplier is rejected because it could make unchanged exposure appear safer. To correct a multiplier downward, explicitly disable the paper stop-risk budget first, make the correction, then re-enable the budget and satisfy its full-portfolio checks before placing further BUY orders. Increases remain subject to completeness and projected-budget checks.

## Scope and limitations
This is a deterministic **paper-simulation** guard, not live execution authorization or a broker stop order. It assumes long-only positions and INR-denominated values. It does not model gaps, slippage, FX conversion, fees/taxes beyond the paper ledger's entry fee basis, short positions, options payoff/margin, borrow, settlement, liquidity, exchange lot/tick rules, or authenticated contract-master data. Stops and multipliers remain user-supplied and can be economically wrong even when structurally valid. Paper marks are not live market prices.

No live broker interface is involved. Live brokerage execution remains disabled.

## Reducing an already-breached budget

The configured limit may be lowered below current open stop-risk. The status endpoint then reports the measured exposure and within_budget=false; it does not rewrite positions or pretend the existing risk disappeared. New BUY orders remain rejected while projected aggregate risk exceeds the limit. Risk-reducing SELL orders remain available, and the status becomes within-budget again only after the persisted open exposure is actually reduced. This is still a paper-only INR long-position estimate.
