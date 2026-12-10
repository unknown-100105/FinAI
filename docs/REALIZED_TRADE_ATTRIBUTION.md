# Realized trade performance attribution

The trading_intelligence.attribution.summarize_trade_attribution primitive
reconciles closed-trade gross P&L, recorded costs and net P&L, then groups
realized contributions by symbol, strategy or side. It reports trade count,
wins/losses, win rate and each group's share of aggregate net P&L.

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
