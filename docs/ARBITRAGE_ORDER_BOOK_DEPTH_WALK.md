# Multi-level order-book depth walk

The `trading_intelligence.order_book` module provides a deterministic research primitive for walking multiple ask levels on a buy leg and multiple bid levels on a sell leg. It reports filled and residual quantity, level count, notional and volume-weighted average price (VWAP). The paired evaluator refuses to calculate a gross spread unless both legs can complete the requested quantity.

## Contract
- Asks are ordered lowest price first; bids highest price first.
- Every level has finite, positive price and size. Duplicate prices and unsorted books are rejected.
- Requested quantity must be finite and positive.
- Insufficient depth returns `ORDER_BOOK_DEPTH_INSUFFICIENT`; no extrapolation occurs.
- Gross edge is computed from both VWAPs only when both legs complete.
- The standalone paired evaluator accepts optional buy/sell fee estimates, a round-trip slippage allowance and a minimum net-edge floor, all in basis points. It reports gross edge, estimated costs and net edge separately; it returns `NO_TRADE / NET_EDGE_BELOW_MINIMUM` unless net edge is strictly above the floor. Defaults are zero for backward compatibility, so callers must explicitly provide realistic cost assumptions.

## Integration status
The strategy-suitability ranker accepts two timestamped venue quote snapshots. When both snapshots include full `asks` and `bids` arrays, it validates that each first depth level agrees with the quote's top-of-book price, walks both buy/sell directions for the requested quantity, and derives gross edge from completed VWAPs. A positive top-of-book cross whose complete depth walk has non-positive gross edge is rejected as `ARBITRAGE_DEPTH_IMPACT_ERASES_GROSS_EDGE`; a positive depth-derived gross edge erased by supplied fees plus slippage is rejected as `ARBITRAGE_NET_EDGE_ERASED_BY_COSTS`. The top-of-book-only path remains available for legacy snapshots that omit all depth arrays and requires sufficient displayed sizes.

The paired helper's cost inputs are explicit caller estimates and are not a substitute for the strategy ranker's independently validated quote/cost contract. This is strategy-suitability integration, not end-to-end scanner-to-order integration or a venue fill simulator. Quote snapshots, fee schedules and slippage estimates are caller-supplied and unauthenticated. Lot/tick rules, queue position, exchange sequencing, latency, funding, borrow, settlement, venue permissions and residual hedge exposure still require independent controls.

## Limitations
Levels are caller-supplied and unauthenticated. Queue position, cancellations, sequencing, latency, fee tiers, funding, borrow, settlement, venue permissions and hedge unwind are not modeled. No order is submitted; live brokerage remains disabled.
