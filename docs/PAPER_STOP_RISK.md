# Paper-ledger stop-risk aggregation

## Purpose

The paper-trading ledger needs a single conservative representation of existing open stop-risk before allocating additional portfolio risk. The helper in `paper_trading/stop_risk.py` computes:

`SUM((average_cost - stop_price) * quantity * multiplier)`

for open long positions.

## Fail-closed behavior

- An open position without a persisted stop or multiplier makes the aggregate **unknown**.
- Unknown is represented by `complete=false` and `total_stop_risk=null`; it must never be coerced to zero or used to grant new risk capacity.
- Flat positions do not require stop metadata.
- Duplicate symbols, non-finite values, non-positive multipliers, and long stops at/above average cost are rejected.
- The helper uses Decimal arithmetic and rounds only the reported currency amount to paise.

## Scope and limitations

This is a pure, deterministic aggregation primitive with unit tests. It is not yet wired into the SQLite ledger's position schema or the BUY transaction. It assumes long-only positions and INR-denominated values. It does not cover gaps, slippage, FX conversion, fees/taxes, short positions, option payoff/margin, borrow, settlement, or exchange contract-master validation. The next integration must persist stop and multiplier metadata per position, invoke this helper inside the same `BEGIN IMMEDIATE` transaction as a BUY, and reject a BUY whenever the existing open-risk snapshot is incomplete or the projected risk budget is exceeded.

No live broker interface is involved.
