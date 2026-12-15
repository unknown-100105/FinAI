# Risk allocator derived-arithmetic guards

## Change

The deterministic portfolio risk allocator now validates finite **derived** values, not only raw request fields. Finite JSON numbers can overflow during multiplication, aggregation, division or venue-step conversion.

The allocator rejects non-finite derived portfolio risk budgets, remaining risk, aggregate notional/exposure caps, group-exposure allowances, candidate entry notional, stop-risk-per-unit, adverse stop-fill reserve, position quantity, quantity-step count, stepped quantity, allocated notional and stop risk. Rejection uses the existing `ValueError` validation contract when a required derived output remains non-finite. An overflowing intermediate bound may safely be dominated by a finite independent cap; the allocator then returns the finite capped quantity rather than rejecting it.

## Regression coverage

`tests/test_trading_risk_budget.py` covers:
- finite account equity and risk percentage whose product overflows the derived risk budget;
- finite entry price and multiplier whose product overflows per-unit notional;
- a tiny positive stop distance whose unconstrained risk-based quantity exceeds the finite floating-point range while the independent notional cap remains finite; the allocator applies the tighter finite cap and returns a finite candidate.

Existing ordinary sizing, long/short, cap, freshness, margin and precision cases remain in the same regression module.

## Scope and limitations

This is numeric-domain hardening, not exchange contract metadata validation. It does not authenticate prices, multipliers, lot sizes, margin schedules, feed timestamps or exposure classifications; it does not atomically reserve risk with a broker; and it does not enable live execution. The allocator remains a paper-sizing/research primitive. No benchmark or production-readiness claim is made.

## Verification

The change is committed on `work/finai-completion-research`. Exact-head GitHub Actions must pass before this tranche is considered CI-verified. No local Windows runtime result is claimed.


## Dec 15 CI correction — finite cap dominates an overflowing intermediate

Exact-head CI for `a2c82c03fe8d227f905c4c49e325d97068903a1b` exposed two incorrect expectations in the new arithmetic regressions:

- The sub-cent precision fixture's risk budget permitted 20 units, not the asserted one. The fixture is now constrained to one unit by setting its risk budget to the corresponding amount; the precision assertions remain unchanged.
- The tiny-stop fixture's raw risk-derived quantity overflows, but the independently calculated notional cap is finite and tighter. The implementation correctly takes the minimum and returns a finite capped allocation. The regression now asserts that safe behavior rather than expecting an exception.

No allocator calculation or risk gate was weakened. Exact-head CI for the corrective commit is pending.


## Dec 15 — exact tick divisibility at extreme decimal scales

The tick-alignment check now scales Decimal coefficients to a common exponent and performs integer modulo. This avoids context-precision-dependent `Decimal %` failures for valid finite prices whose tick quotient contains more digits than the default Decimal context. It still rejects off-grid values and uses the decimal representation of the parsed numeric input; it does not infer or authenticate exchange tick metadata.

Regression coverage includes a valid ratio around 10^600 and an off-grid price at the same scale. Exact-head Actions must pass before this change is marked verified. No exchange feed or broker integration is implied.
