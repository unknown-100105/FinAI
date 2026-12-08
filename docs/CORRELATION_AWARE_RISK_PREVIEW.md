# Correlation-aware portfolio volatility preview

FinAI now exposes `POST /api/v1/portfolio-risk/correlation-preview` as a deterministic,
explicit-input risk diagnostic. It complements (does not replace) stop-risk,
gross-notional, issuer/sector and margin checks.

## Request contract

```json
{
  "positions": [
    {"symbol":"NIFTYETF","weight":0.35,"annualized_volatility":0.18},
    {"symbol":"GOLDETF","weight":0.15,"annualized_volatility":0.14},
    {"symbol":"CASH","weight":0.0,"annualized_volatility":0.0,"candidate":true}
  ],
  "correlations": {
    "NIFTYETF":{"NIFTYETF":1.0,"GOLDETF":-0.05,"CASH":0.0},
    "GOLDETF":{"NIFTYETF":-0.05,"GOLDETF":1.0,"CASH":0.0},
    "CASH":{"NIFTYETF":0.0,"GOLDETF":0.0,"CASH":1.0}
  },
  "max_annualized_volatility":0.20
}
```

Mark at most one final position with `candidate: true` to obtain a candidate-included
NO_TRADE decision. Otherwise the endpoint reports current portfolio volatility.
Weights are signed fractions of equity; short weights are negative. Volatility is an
annualized fraction. Correlation rows must be complete, symmetric, bounded and
positive semidefinite. Invalid or incomplete matrices return HTTP 422.

## Important boundaries

- This API does not fetch prices, estimate covariance, authenticate source data,
  or choose a lookback window. The caller must supply comparable point-in-time
  volatility and correlation estimates.
- The positive-semidefinite check rejects mathematically inconsistent matrices;
  it does not establish statistical reliability or stability under regime shifts.
- This is a preview only: it does not reserve risk atomically, create paper orders,
  or replace the paper ledger's stop-risk and exposure controls.
- No live brokerage route is added. The response explicitly reports
  `preview_only=true`, `orders_created=0`, and `live_execution=false`.
- The estimator is a covariance-based volatility diagnostic, not a tail-risk,
  drawdown, VaR/ES or guarantee of diversification.

The implementation intentionally uses standard-library Python only. A future
integration must source trusted returns, apply shrinkage/robust estimation and
time-window controls, then reserve correlated risk inside the same transaction
that enforces paper-order placement. No performance or predictive benchmark is
claimed; this change is covered by deterministic unit and API regression tests.
