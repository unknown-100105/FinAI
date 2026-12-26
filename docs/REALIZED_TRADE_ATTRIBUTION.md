# Realized trade performance attribution

The trading_intelligence.attribution.summarize_trade_attribution primitive
reconciles closed-trade gross P&L, recorded costs and net P&L, then groups
realized contributions by symbol, strategy or side. It reports trade count,
wins/losses/breakeven counts, win and breakeven rates (breakeven percentages retain eight decimal places), and each group's share of aggregate net P&L. Breakeven trades (net P&L exactly zero at the supplied currency precision) are not classified as wins or losses; their count and rate are shown separately. Empty samples return a zero breakeven count and a null rate. The
portfolio-level response also includes average net winner/loser, gross profit factor and net profit factor, matching
the per-group diagnostics. Net profit factor uses net P&L after recorded costs;
gross profit factor uses gross P&L before costs. Each factor is explicitly
undefined when its denominator has no losses; empty samples return null metrics.

## Contract and safety

- Inputs are closed trade records; the function does not fetch prices, mutate
  the paper ledger, or place orders.
- gross_pnl - trade_costs = net_pnl is enforced within a small currency
  rounding tolerance. Boolean, non-finite and negative cost values reject.
- Missing group labels reject; they are not silently placed in an unknown
  bucket. Empty trade sets produce a valid empty summary.
- Contribution percentages are null when total net P&L is zero.
- This is descriptive realized attribution, not causal attribution, alpha
  proof, tax reporting, open-position valuation or authenticated provenance.

The primitive is independent of a database or external model, so it can be
reused by backtest and paper-ledger adapters without a runtime dependency.
It is not yet exposed as a public API or connected to the paper journal;
those integration steps remain outstanding.


## Backtest API integration

The Trading Intelligence `POST /api/v1/trading-intelligence/backtest` response includes
`realized_attribution` grouped by symbol, strategy and side. A single-symbol,
single-strategy backtest enriches each closed trade with those dimensions.

The backtest engine's trade-level `gross_pnl` is calculated from slippage-adjusted
fills, while `trade_costs` records fees plus slippage. To keep the attribution
contract's explicit reconciliation `gross - costs = net`, the API constructs
pre-cost gross as `net_pnl + total recorded execution costs`. It labels this
basis in the response rather than misrepresenting the engine's slippage-adjusted
gross field. This is descriptive research output; it does not change fills,
metrics, portfolio accounting or the paper ledger.


## Paper-journal distribution diagnostics

The persistent paper journal's grouped closed-trade attribution also reports
median, best and worst realized P/L per closed journal entry. Median is the
middle observation (or the arithmetic mean of the two middle observations)
after sorting the group's realized P/L values. Best and worst are observed
sample extremes, not expected outcomes. These values are derived from immutable
simulated fill snapshots and user-linked journal groups.

The existing small-sample warning remains important: median and extremes can be
unstable with few trades. Tag groups are overlapping when one entry has multiple
tags, so tag totals must not be summed as if they were mutually exclusive.
