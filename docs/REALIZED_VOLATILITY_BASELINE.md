# Realized-volatility estimators

FinAI provides dependency-free sample and EWMA estimators in
`trading_intelligence/realized_volatility.py`.

## Sample baseline

Close-to-close log returns are summarized using sample standard deviation
(Bessel correction), then annualized by the square root of the caller-supplied
period count. At least three finite, strictly positive closes are required.
This is descriptive historical volatility, not a forecast.

## EWMA alternative

The optional `estimator="ewma"` uses the RiskMetrics-style recursion
variance[t] = lambda * variance[t-1] + (1-lambda) * return[t]^2, initialized
with the first squared log return. The final variance is a one-step conditional
estimate. The default decay is 0.94: a fixed, visible assumption, not a fitted
parameter or universally appropriate market constant.

The result also exposes the decay half-life in observation periods:
`log(0.5) / log(lambda)`. This describes how quickly the weight of an old
squared-return shock halves under the recursion; it is not the half-life of
volatility itself and does not establish forecast quality.

Both estimators are deterministic, inspectable, keyless, CPU-only and add no
runtime dependency. The caller must select a defensible instrument/session
calendar, annualization factor and adjusted point-in-time price series.

## Alternatives and promotion rule

GARCH-family conditional volatility, range-based estimators and realized-kernel
methods may be evaluated against these baselines. Complexity alone is not a
promotion criterion. Promotion requires chronological walk-forward and
untouched holdout comparisons, parameter sensitivity, calibration/coverage
checks where applicable, and recorded latency/resource measurements. No
benchmark advantage is claimed here.

## Boundaries

Neither result is option-implied volatility, a calibrated portfolio risk limit,
a guaranteed future range, or a standalone trading signal. Neither bypasses
freshness, liquidity, suitability, portfolio-risk or NO_TRADE gates. No market
data is fetched and no trades are created.
