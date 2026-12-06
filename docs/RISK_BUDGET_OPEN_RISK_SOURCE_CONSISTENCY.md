# Risk-budget open-risk source consistency

**Implemented:** 2026-12-06  
**Scope:** `POST /api/v1/trading-intelligence/portfolio/risk-budget`

When a request supplies both `open_positions` and `open_risk_amount`, the API now derives stop-risk from the supplied position snapshot and compares the caller's aggregate value with that derived total. A difference greater than ₹0.01 is rejected with HTTP 422 instead of silently ignoring the conflicting value. When the values agree within tolerance, the derived amount is used for allocation.

This prevents a request from presenting one position snapshot while simultaneously supplying a materially smaller or larger aggregate stop-risk number. The comparison uses the same persisted-stop aggregation semantics as the existing risk preview.

## Boundaries

- The positions remain request-supplied data; this check does not authenticate them against the paper ledger.
- The ₹0.01 tolerance is a currency-rounding tolerance, not a market-risk tolerance.
- It does not make allocation and order placement atomic and does not protect against concurrent requests.
- Stop risk remains dependent on known stop prices and caller-supplied multipliers; unknown stop risk continues to fail closed.
- It is not a broker pre-trade control and does not enable live execution.

## Regression coverage

- A mismatched aggregate and position snapshot is rejected.
- A matching aggregate and position snapshot is accepted and the derived risk is used.

The change is covered by the Core Validation and Full Python Regression workflows; check those workflows against the exact PR head before treating the commit as verified.
