# Minimum net reward-to-risk gate

The deterministic portfolio risk-budget allocator supports an optional portfolio-level `minimum_reward_risk_ratio` (default `0`, maximum `1000`). A candidate's ratio is:

```text
net expected edge (basis points after estimated round-trip costs)
-------------------------------------------------------------------
stop-risk distance (basis points, including explicit adverse stop-fill reserve)
```

Candidates below the configured threshold return `NO_TRADE / REWARD_RISK_BELOW_MINIMUM`. Results expose `risk_distance_bps` and `reward_risk_ratio`. The default is disabled for backward compatibility. The API rejects booleans, non-finite values and out-of-range thresholds.

This is a deterministic screening ratio, not a probability, forecast, guaranteed return, or proof of positive expectancy. The numerator still depends on caller-supplied edge and cost estimates. It does not model option nonlinearities, financing, taxes, borrow, gap risk beyond the explicit stop reserve, or execution uncertainty. A passing result is only a paper/research sizing candidate; it is never live-order authorization.

Inputs must use consistent currency and basis-point conventions. Authenticated market data and venue contract specifications remain separate prerequisites.

## Tests

Regression coverage checks a cost-adjusted ratio below and above the threshold, invalid bounds and API schema propagation. Exact-head CI must pass before this change is marked verified; the GitHub connector does not execute local tests.
