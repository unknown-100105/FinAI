# Paper-ledger stop-risk aggregation

## Purpose

The paper-trading ledger needs a conservative representation of existing open stop-risk before allocating additional portfolio risk. The helper in `paper_trading/stop_risk.py` computes:

`SUM(CEILING_TO_PAISE((average_cost - stop_price) * quantity * multiplier))`

for open long positions.

## Fail-closed behavior

- An open position without a persisted stop or multiplier makes the aggregate **unknown**.
- Unknown is represented by `complete=false` and `total_stop_risk=null`; it must never be coerced to zero or used to grant new risk capacity.
- Flat positions do not require stop metadata.
- Duplicate symbols, non-finite values, non-positive multipliers, and long stops at/above average cost are rejected.
- The calculation uses Decimal arithmetic. Every positive position risk rounds **up** to the next INR paisa. This avoids reporting a small positive exposure as zero; the portfolio total is the sum of these conservative displayed amounts.

## Scope and limitations

This is a deterministic aggregation primitive with unit tests. It is not yet atomically enforced by the SQLite BUY transaction. It assumes long-only positions and INR-denominated values. It does not cover gaps, slippage, FX conversion, fees/taxes, short positions, option payoff/margin, borrow, settlement, or exchange contract-master validation. The next integration must invoke it against persisted position/stop/multiplier rows inside the same `BEGIN IMMEDIATE` transaction as a BUY, and reject a BUY whenever the existing open-risk snapshot is incomplete or the projected risk budget is exceeded.

No live broker interface is involved.

## Active-budget multiplier integrity

A contract multiplier is user-supplied metadata and directly scales the displayed stop-risk estimate. While the aggregate stop-risk budget is enabled, lowering a persisted multiplier is rejected: it could make unchanged exposure appear compliant without reducing the position. To correct a multiplier downward, explicitly disable the paper stop-risk budget first, make the correction, then re-enable the budget and satisfy its full-portfolio checks before placing further BUY orders. Increasing a multiplier remains fail-closed against unknown open-position risk and projected budget overrun. This is a paper-simulation guard, not exchange contract-master validation.
