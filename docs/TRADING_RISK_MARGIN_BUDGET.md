# Caller-supplied margin-aware candidate sizing

## Scope

The standalone `POST /api/v1/trading-intelligence/portfolio/risk-budget` allocator can optionally constrain candidates with an estimated initial-margin budget. This supplements (it does not replace) the shared stop-risk and new-notional limits.

- Supply `available_margin_amount` at request level.
- Supply `initial_margin_per_unit` for each margin-bearing candidate.
- The allocator shares the supplied amount across candidates in descending net-edge order and rounds quantities down to each caller-supplied `quantity_step`.
- If a candidate supplies `initial_margin_per_unit` without a request-level `available_margin_amount`, the request is rejected.
- Responses expose `estimated_initial_margin`, `available_margin_budget` and `remaining_margin_budget`; a candidate that cannot fit one quantity step receives `NO_TRADE / AVAILABLE_MARGIN_EXHAUSTED`.

## Important limitations

These are user/provider-supplied assumptions, not venue-sourced margin requirements. No exchange contract master, intraday/overnight span margin, portfolio offsets, options strategy margin, maintenance-margin liquidation, collateral haircuts, currency conversion or margin-call simulation is implemented here. A candidate without `initial_margin_per_unit` is not constrained by this margin budget. Do not use this as a broker pre-trade check. Live brokerage remains disabled.

## Evidence

Unit regressions cover shared-budget exhaustion, ranking, missing-budget rejection and invalid/non-finite values in `tests/test_trading_risk_budget.py`. The endpoint uses the strict Pydantic candidate/request schemas in `app/trading_intelligence_api.py`. Exact-head CI is required before treating this tranche as tested; no exchange validation is implied.


## Explicit margin-required declaration

A candidate may set `margin_required: true` when the instrument/strategy requires margin. In that case both `initial_margin_per_unit` and request-level `available_margin_amount` are mandatory; otherwise the allocator rejects the request instead of treating missing margin data as unconstrained. Cash instruments may leave the flag false. This is a caller declaration, not automatic instrument classification: incorrect metadata can still produce an unsafe estimate. The strict API schema accepts a boolean only. Regression tests cover both missing-input failure modes and schema typing.
