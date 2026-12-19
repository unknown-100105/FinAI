---
name: backtesting-risk
description: "Use when implementing or reviewing backtests, walk-forward evaluation, portfolio simulation, risk sizing, options or arbitrage research, paper-trading controls, execution assumptions, or performance attribution in FinAI."
---

# Backtesting and Risk Engineering

## Mission

Make simulated performance and risk outputs conservative, reproducible and auditable. A passing test suite does not establish a profitable strategy, realistic fills, exchange compliance or production safety.

## Required workflow

1. Trace the full path from input data through signal, candidate ranking, sizing, risk checks, simulated order/fill, ledger update and reporting. Identify which component is authoritative for each invariant.
2. Read the existing engines before changing them. Reuse contracts under trading_intelligence/, paper_trading/, portfolio/ and finance_engine/. Keep one source of truth for financial state and avoid duplicating risk rules in UI code.
3. Define event ordering explicitly. A strategy may use only information available at the decision time. Do not use the current bar's close to make a decision that assumes execution at that same close unless the execution convention explicitly models that timing.
4. Separate calibration, model selection, validation and untouched holdout chronologically. Use purge/embargo where overlapping labels or holding periods can leak information. Never randomly shuffle time-series observations as a substitute for a time-aware split.
5. Make portfolio accounting explicit: cash, positions, average cost, realized/unrealized P&L, fees, dividends, splits, corporate actions, FX, leverage, collateral, margin and settlement where relevant.
6. Model execution conservatively: bid/ask spread, commissions, taxes, slippage, market impact, liquidity/participation limits, partial fills, rejections, latency, gaps and venue constraints when data supports them. Record every omitted cost and do not label gross returns as net returns.
7. Enforce risk limits at the authoritative server/domain/ledger boundary, not only in the frontend. For state-changing paper operations, inspect transaction boundaries, rollback behavior, concurrent requests and idempotency.
8. Validate edge cases: zero/negative values, non-finite numbers, missing/stale/future data, invalid stop side, quantity step, tick size, contract multiplier, unprotected positions, exhausted budgets, partial fills and restarts.
9. Run focused tests, the relevant regression suite and repository CI. Record the exact commit SHA and the exact CI workflows that passed. Prior-head results do not verify a newer commit.

## Risk and evaluation rules

- Use deterministic, auditable finance calculations for notional, exposure, stop risk, fees and portfolio constraints. Do not delegate hard risk gates to an LLM.
- Never infer exchange contract specifications, lot sizes, tick sizes, margin offsets, expiry, assignment, delivery or settlement from a symbol name. Require a trusted instrument master or abstain.
- Distinguish caller-declared metadata from server-validated or exchange-authenticated facts. A boolean such as data-valid, margin-valid or synchronized-quotes-valid is not proof of validation.
- Aggregate exposure using the correct gross/net policy. Do not assume LONG and SHORT positions hedge each other unless the risk model explicitly supports and validates that offset.
- Fail closed when required risk inputs are absent or inconsistent. Return an explicit NO_TRADE / unavailable reason instead of silently substituting zero risk, zero costs or synthetic liquidity.
- Report drawdown, volatility, tail loss, turnover, exposure, trade count, win/loss distribution, benchmark-relative results and uncertainty where relevant. Include the exact sample and cost assumptions.
- Keep paper trading isolated from brokerage execution. No live order, broker connection, credential, or execution switch may be enabled as a convenience.

## Mandatory distinction in reports

Label each result as one of: unit-tested calculation; research simulation; paper-ledger behavior; integration-tested workflow; or externally verified market/runtime behavior. Do not collapse these evidence levels into a production-ready claim.

## FinAI boundaries

The default project path is keyless and offline-capable. Do not introduce a paid feed or service as a mandatory dependency. Synthetic fixtures must be identified as synthetic. Do not claim real-market validation or user-machine verification unless it was actually performed.
