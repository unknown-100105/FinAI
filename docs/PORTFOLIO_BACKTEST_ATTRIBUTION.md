# Portfolio backtest realized attribution

The `POST /api/v1/trading-intelligence/portfolio-backtest` endpoint now returns
the same deterministic `realized_attribution` object as the single-instrument
backtest endpoint. It groups closed trades by symbol, strategy and side, and
reconciles grouped net P&L to the portfolio backtest metrics.

## Accounting contract

- Attribution consumes closed trades emitted by the portfolio simulator.
- Pre-cost gross is reconstructed as `net_pnl + trade_costs` so the attribution
  primitive can enforce `gross_pnl - trade_costs = net_pnl`.
- The response explicitly labels this reconstructed gross basis. It does not
  reinterpret the engine's slippage-adjusted trade gross field.
- Empty trade sets remain valid and produce empty groups with zero totals.

## Boundaries

This is realized descriptive attribution only. It excludes open/unrealized
positions, financing, borrow, dividends, taxes and external cash flows unless
those are already represented in the simulator's closed-trade records. It does
not prove alpha, skill or causality. The equal-sleeve portfolio simulator still
has its documented no-shared-cash/no-correlation limitations; the shared-cash
engine remains a separate research path. No paper ledger is mutated and no
brokerage orders are placed.
