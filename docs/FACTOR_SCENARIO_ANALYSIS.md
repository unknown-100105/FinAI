# Factor-shock scenario analysis

A deterministic, keyless linear sensitivity engine applies explicit fractional factor shocks to signed position market values and caller-supplied factor betas. It returns portfolio P&L and signed per-position contributions, making hedge offsets visible.

## Boundaries

- Research sensitivity only; not a forecast, VaR, expected shortfall, calibrated causal model, or trade signal.
- Every position must declare at least one factor exposure. Unknown scenario factors fail closed; an omitted factor in a scenario contributes zero.
- Inputs are caller-supplied and unauthenticated. No nonlinear options Greeks, convexity, liquidity, borrow/funding, taxes, margin, settlement, or execution effects.
- Never use this result to enable live execution.

Focused tests cover signed hedge attribution, duplicate normalized symbols, unknown factors, bounds, booleans, NaN and infinity. No predictive-accuracy or performance claim is made.
