# Deterministic market-regime diagnostics

`trading_intelligence.market_regime.classify_market_regime` provides a dependency-free, deterministic diagnostic for strategy screening.

## Contract

- Input: ordered positive finite closes, a timezone-aware observation timestamp, and optionally an aware clock.
- Output labels: `TRENDING_UP`, `TRENDING_DOWN`, `HIGH_VOLATILITY`, `MEAN_REVERTING`, or `UNCLASSIFIED`.
- Insufficient/invalid bars, missing or naive timestamps, stale/future observations, and invalid configuration return `NO_TRADE`.
- Valid classifications return `SCREEN_ONLY`. This is deliberately not a buy/sell signal, forecast, confidence score, or evidence of an edge.
- Trend strength is absolute endpoint return. Volatility is population standard deviation of log returns annualized by the caller's periods-per-year assumption. High volatility takes precedence over trend.
- Thresholds are screening heuristics, not universal market constants. They must be selected and validated by instrument, bar interval, session and data vendor.

## Integration boundary

The function does not fetch or authenticate market data, infer missing bars, adjust for corporate actions, identify sessions, or check survivorship/look-ahead bias. A trusted server-side adapter must supply point-in-time bars and timestamps. A caller must combine this diagnostic with costs, liquidity, suitability, calibrated edge, portfolio exposures and risk limits. `SCREEN_ONLY` must never bypass the existing NO_TRADE gates or authorize a paper/live order.

The module uses only the Python standard library and requires no model weights, API keys, GPU, hosted inference, or recurring service. It is not yet wired into the scanner UI or strategy ranking pipeline; that integration remains a separate tested step.

## Validation

`tests/test_market_regime_diagnostics.py` covers missing/stale/future timestamps, invalid/short input, trend/flat/high-volatility labels and timezone-awareness. CI must pass on the exact branch head before this change is marked verified. No market-performance benchmark is claimed.
