# Dec 20 — suitability evidence optional-default correction

## Failure recovered from exact-head CI

On parent head `ca880f8536ed0d56306185733faf731260e4a92d`, both Core Validation (run [50517744054](https://github.com/unknown-100105/FinAI/actions/runs/50517744054)) and Full Python Regression (run [50517743974](https://github.com/unknown-100105/FinAI/actions/runs/50517743974)) failed only at `tests/test_paper_trading.py::test_concurrent_suitability_gated_buys_share_one_atomic_stop_budget`.

The test's direct ledger call omitted optional suitability fields. The ledger adapter materialized those omissions as explicit `None`, overriding the defaults in `SuitabilityInput`; the suitability evaluator rejected both otherwise-valid candidates as invalid evidence before the intended concurrent stop-budget reservation could be exercised.

## Correction

- `trading_intelligence/suitability_gate.py` now maps explicit `None` to the dataclass's documented defaults for optional cost, minimum-net-edge, drawdown, confidence-threshold and kill-switch fields.
- Required evidence remains strict: timestamp, gross edge, fee/slippage, risk and metadata are not defaulted. Explicit risk/freshness failures still return `NO_TRADE`.
- Added `tests/test_suitability_optional_defaults.py` to cover a valid nullable-optional candidate and fail-closed risk/metadata cases.
- No paper-ledger risk limit was relaxed; the stop-budget race still requires exactly one accepted reservation.

## Verification state

Implementation and regression tests are committed on `work/finai-completion-research`. GitHub Actions for the new exact head must complete before this correction is marked CI-verified. No local test execution or Windows runtime test is claimed.

PR #27 remains draft/open/unmerged. `main` is untouched. Paper-only; no credentials, paid services, live feeds or broker orders.
