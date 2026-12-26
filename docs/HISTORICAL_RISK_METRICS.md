# Historical portfolio loss measures

FinAI can calculate empirical Value-at-Risk (VaR) and Conditional VaR (CVaR,
also called expected shortfall) from a return series that the user supplies to the
portfolio analysis API or the Portfolio workspace.

## Definitions

Returns are entered as percentage values per period in the UI (e.g. 1.2, -0.5,
0.8) and converted to decimal returns for the API. The API accepts up to 5,000
observations.

- Loss is defined as the negative of the period return.
- VaR uses the empirical nearest-rank quantile: sorted losses at rank
  ceil(confidence × n), using one-based rank.
- CVaR is the arithmetic mean of all observations whose loss is greater than or
  equal to the VaR threshold. Tied values at the threshold are included.
- Both 95% and 99% confidence measures are reported as percentages per period.
- The risk-free rate is supplied as an annual decimal, and periods-per-year
  controls annualized volatility and Sharpe only; VaR/CVaR remain per-period.

## Limitations

These are backward-looking empirical estimates based only on the supplied sample.
They are not predictions or guarantees. Samples under 100 observations produce a
warning; fewer than 1,000 observations also produce a warning for 99% tail
metrics. The calculations assume consistent period frequency and do not model
time-varying volatility, liquidity, market impact, leverage, missing data, or
future distribution changes. They do not constitute financial advice.

## API

POST /api/v1/portfolio/analyze

Include periodic_returns, risk_free_rate_annual, and periods_per_year. When the
return series is omitted, historical-risk output remains null. VaR/CVaR are
additive report fields; existing valuation and concentration fields are unchanged.
