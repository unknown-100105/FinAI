# Protective-stop updates under an active paper risk budget

Protective stops are persisted simulation metadata. They do not submit broker orders or guarantee execution at the stop price.

## Budget enforcement

When the persisted aggregate stop-risk budget is enabled:

- A stop cannot be cleared. Disable the budget explicitly before clearing protection; new BUYs remain subject to the budget gate when it is re-enabled.
- A stop cannot be widened when the complete portfolio risk would exceed the configured budget.
- A stop can be tightened even if existing exposure is already over budget, because a higher stop on a long position reduces modeled stop distance.
- Legacy open positions without stops can be protected incrementally. Adding the first stop to an unprotected position is allowed so an account with multiple legacy positions does not become impossible to repair.
- While any open position remains unprotected, the risk summary remains incomplete and new BUY orders are rejected. A known stop on another position cannot be widened while that incomplete exposure exists.
- Once all positions are protected, a stop change is checked against the aggregate budget inside the same `BEGIN IMMEDIATE` transaction as the stop update.

The budget is an INR stop-distance model based on fee-inclusive average cost, stored contract multipliers and conservative per-position rounding. It excludes gaps, liquidity, slippage, taxes, margin, FX conversion, and stop execution failure. Contract multipliers are user-supplied, not exchange-verified.

## Verification

Regression coverage is in:
- `tests/test_paper_stop_risk_budget.py`
- `tests/test_paper_stop_risk_budget_api.py`

The tests cover stop widening, stop clearing, tightening, and incremental protection of multiple legacy positions. Exact-head CI must pass before these changes are marked verified.
