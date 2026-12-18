# December 15 — extreme-scale tick test CI repair

## Finding

The exact-head CI run for `224237bbc8a36d6b0035c6f80f126cd344d3f30e` found one incorrect assertion in the new extreme-decimal tick regression. The aligned candidate used a notional vastly larger than account equity. The allocator correctly validated its tick alignment, then stopped at the earlier shared new-notional ceiling. The test incorrectly expected the later `NO_AFFORDABLE_POSITION` reason.

## Correction

The regression now asserts `AGGREGATE_NEW_NOTIONAL_CAP_EXHAUSTED` and zero allocated units for the aligned extreme candidate. Its companion off-grid case still asserts the tick-alignment validation error. This separates the two behaviors without changing production sizing or risk logic.

## Verification evidence

Before this test-only correction, exact-head CI reported:
- Core Validation backend-keyless: 1,189 passed, 1 failed.
- Full Python Regression: 1,642 passed, 1 failed.
- The sole failure in both jobs was the same incorrect expected reason in `tests/test_trading_risk_budget.py`.
- Frontend build, Windows launcher parse, RAG keyless, Knowledge Substrate, Research Schema, Concept Bottleneck and Agent Skills checks passed.

The correction is committed separately. Its exact-head CI must complete before it is marked verified. No local test execution or Windows runtime test is claimed.

No production code changed in this repair. Live brokerage remains disabled; no credentials, paid resources or live market data are used.
