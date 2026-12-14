# Realized-volatility baseline

FinAI now includes a dependency-free statistical baseline at
`trading_intelligence/realized_volatility.py`.

## Method

- Compute close-to-close logarithmic returns.
- Estimate period volatility using sample standard deviation (Bessel correction).
- Annualize by multiplying by the square root of caller-supplied periods per year.
- Require at least three finite, strictly positive close prices.

## Why this baseline

It is deterministic, inspectable, keyless, CPU-only and has no additional runtime
dependency. It is appropriate as a descriptive baseline for risk context and
for comparison against more complex estimators. It does not infer an exchange
calendar; the caller must select a defensible annualization factor and adjusted,
point-in-time price series.

## Alternatives and promotion rule

GARCH-family conditional volatility, EWMA, range-based estimators and
realized-kernel methods may be evaluated against this baseline. They are not
selected merely because they are more complex. Promotion requires chronological
walk-forward and untouched holdout comparisons, parameter sensitivity,
calibration/coverage checks where applicable, and recorded latency/resource
measurements. No benchmark advantage is claimed by this implementation.

## Boundaries

The result is historical descriptive volatility, not implied volatility, a
forward forecast, an option volatility surface, a guaranteed risk bound or a
standalone trading signal. It must not bypass freshness, liquidity, suitability,
portfolio-risk or NO_TRADE gates. No market data is fetched and no trades are
created.


## Regression coverage

`tests/test_realized_volatility.py` covers constant-price zero volatility, sample log-return standard deviation, annualization, scale invariance, insufficient history, invalid/non-finite prices, boolean coercion and invalid annualization windows. `tests/test_task_model_selector.py` verifies the keyless task recommendation. These are committed tests; their execution status must be read from Actions for the exact branch head.
