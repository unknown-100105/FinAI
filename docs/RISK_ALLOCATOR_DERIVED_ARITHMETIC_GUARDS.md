# Risk allocator derived-arithmetic guards

## Change

The deterministic portfolio risk allocator now validates finite **derived** values, not only raw request fields. Finite JSON numbers can overflow during multiplication, aggregation, division or venue-step conversion.

The allocator rejects non-finite derived portfolio risk budgets, remaining risk, aggregate notional/exposure caps, group-exposure allowances, candidate entry notional, stop-risk-per-unit, adverse stop-fill reserve, position quantity, quantity-step count, stepped quantity, allocated notional and stop risk. Rejection uses the existing `ValueError` validation contract so an API caller cannot receive an apparently valid allocation containing `Infinity` or `NaN`.

## Regression coverage

`tests/test_trading_risk_budget.py` covers:
- finite account equity and risk percentage whose product overflows the derived risk budget;
- finite entry price and multiplier whose product overflows per-unit notional;
- a tiny positive stop distance whose computed position quantity exceeds the finite floating-point range.

Existing ordinary sizing, long/short, cap, freshness, margin and precision cases remain in the same regression module.

## Scope and limitations

This is numeric-domain hardening, not exchange contract metadata validation. It does not authenticate prices, multipliers, lot sizes, margin schedules, feed timestamps or exposure classifications; it does not atomically reserve risk with a broker; and it does not enable live execution. The allocator remains a paper-sizing/research primitive. No benchmark or production-readiness claim is made.

## Verification

The change is committed on `work/finai-completion-research`. Exact-head GitHub Actions must pass before this tranche is considered CI-verified. No local Windows runtime result is claimed.
