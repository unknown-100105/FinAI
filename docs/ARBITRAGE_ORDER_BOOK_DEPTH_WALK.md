# Multi-level order-book depth walk

The `trading_intelligence.order_book` module provides a deterministic research primitive for walking multiple ask levels on a buy leg and multiple bid levels on a sell leg. It reports filled and residual quantity, level count, notional and volume-weighted average price (VWAP). The paired evaluator refuses to calculate a gross spread unless both legs can complete the requested quantity.

## Contract
- Asks are ordered lowest price first; bids highest price first.
- Every level has finite, positive price and size. Duplicate prices and unsorted books are rejected.
- Requested quantity must be finite and positive.
- Insufficient depth returns `ORDER_BOOK_DEPTH_INSUFFICIENT`; no extrapolation occurs.
- Gross edge is computed from both VWAPs only when both legs complete.

## Integration status
This is an independently tested primitive. The strategy-suitability endpoint still consumes top-of-book quote evidence and does not yet consume this multi-level structure. It is not end-to-end scanner integration or a fill simulator. Integration must validate instrument identity, synchronized timestamps, side-specific depth, fee schedules, lot rules and residual exposure.

## Limitations
Levels are caller-supplied and unauthenticated. Queue position, cancellations, sequencing, latency, fee tiers, funding, borrow, settlement, venue permissions and hedge unwind are not modeled. No order is submitted; live brokerage remains disabled.
