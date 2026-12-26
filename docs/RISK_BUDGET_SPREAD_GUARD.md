# Caller-supplied spread ceiling in portfolio risk sizing

The portfolio risk-budget candidate accepts optional `observed_spread_bps` and `max_spread_bps`. Supply both together. If the observed spread exceeds the candidate ceiling, the allocator returns `NO_TRADE / SPREAD_EXCEEDS_LIMIT` with zero units, even when the estimated net edge is otherwise positive.

Both values are finite and bounded by the API schema. The allocator validates the pair and echoes the values in its response for auditability.

## Safety boundary

This is a pre-sizing filter, not live liquidity intelligence. The values are caller-supplied and unauthenticated; the allocator does not verify bid/ask provenance, exchange sequence, midpoint convention, quote depth, market impact, venue, or quote age independently. Production feed adapters must derive spread consistently from trusted bid/ask data and bind it to authenticated, fresh observations. An omitted spread pair leaves this optional guard inactive; it does not mean the market is liquid. No brokerage orders are created.