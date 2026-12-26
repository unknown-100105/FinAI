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


## Fee calculation correction — Dec 13, 2026

The paired depth evaluator now applies buy and sell fee rates to their respective leg VWAP notionals rather than subtracting the sum of both fee rates from gross edge as though both legs had the buy notional. Net edge is:

`(sell_vwap × (1 − sell_fee) − buy_vwap × (1 + buy_fee)) / buy_vwap × 10,000 − round_trip_slippage_bps`.

The reported estimated cost is gross edge minus this net edge. A regression covers asymmetric buy/sell fee rates and confirms the exact cash-flow calculation. Fee and slippage values remain caller estimates; this correction does not authenticate venue schedules or model taxes, funding, borrow, latency, market impact or fill risk.

## Cash-flow identity regression — Dec 13, 2026

The regression suite now checks the fee calculation across several asymmetric buy/sell price and fee combinations, including sub-unit prices. For each case, expected net edge is independently derived from per-unit buy cash outflow and sell cash proceeds, with round-trip slippage deducted once. The test also verifies that gross edge minus net edge equals the reported estimated cost. This is an algebraic contract test using deterministic fixtures, not a benchmark or a venue-fee validation.

The test-only follow-up is committed at `ea60328d0938b461768dd52e235134913c4d2d63`. Exact-head CI was not yet returned by the Actions/status lookup at documentation time; this commit is not marked CI-verified.


## Optional quote timestamp freshness gate

The evaluate_two_venue_depth helper can require timezone-aware buy- and sell-leg observation timestamps. When enabled, missing timestamps, malformed/naive timestamps, materially future-dated observations, either leg exceeding the maximum age, or cross-leg timestamp skew above the configured limit force NO_TRADE with a machine-readable reason. The evaluator returns per-leg age and skew diagnostics.

The check is opt-in for compatibility with existing offline fixtures. Callers can pass a fixed now timestamp for deterministic replay; otherwise the helper uses current UTC time. Defaults are a 5-second maximum quote age and 1-second maximum cross-leg skew.

This validates only caller-supplied timestamp shape, age and synchronization. It does not authenticate a feed, venue identity, sequence number, clock source, depth snapshot atomicity or fillability. Production adapters must attach trusted server-side observations; client-supplied timestamps must not be treated as authenticated provenance. Tests cover missing, stale, skewed, future, naive and malformed observations plus valid synchronized evidence.


## Quote-currency P&L estimates

The evaluator now reports buy and sell executed notionals, gross quote-currency P&L,
each leg's fee estimate, round-trip slippage estimate, and estimated net quote-currency
P&L when (and only when) both depth walks completely fill the requested quantity.
Buy fees are calculated on buy notional and sell fees on sell notional; the caller's
slippage bps assumption is applied once to buy notional, consistent with the existing
net-edge calculation.

The quote currency is deliberately labelled
`UNSPECIFIED_CALLER_INSTRUMENT_QUOTE`: the endpoint does not parse exchange contract
metadata or prove the quote denomination. Partial depth, stale/future/skewed quote
timestamps, or costs that erase the edge still produce `NO_TRADE`; incomplete depth
does not emit a misleading partial P&L estimate.

These are estimates from caller-supplied, unauthenticated books and fee/slippage
assumptions, not executable returns. Funding, borrow, taxes, FX conversion, queue
priority, latency, market impact beyond the supplied slippage assumption, and
settlement are not inferred. Live feeds and brokerage execution remain disabled.


## Fail-closed cash-flow reporting for invalid quote timing — Dec 13, 2026

A depth-complete book is not sufficient evidence for a monetary P&L estimate when
optional timestamp evidence is present but invalid. If either observation is
future-dated, stale, missing from a partial pair, or outside the configured
cross-venue skew, all quote-currency monetary fields (both notionals, gross P&L,
per-leg fees, slippage amount and net P&L) are now null. Depth consumption and
edge diagnostics remain available to explain the NO_TRADE decision.

This prevents a stale or temporally inconsistent snapshot from being presented
as a current cash-flow estimate. When timestamps are not supplied at all, the
legacy offline fixture mode remains available and is explicitly not authenticated
market evidence. Regression coverage includes future, stale and skewed quotes
with otherwise complete depth.


## API identifier hygiene — Dec 13, 2026

The research-only two-venue depth endpoint now trims surrounding whitespace from the instrument and venue identifiers before returning them in audit metadata. Blank identifiers and ASCII control characters (including tabs/newlines) are rejected at request validation; venue identity is compared after normalization, so whitespace/case variants cannot disguise the same venue as two distinct venues. This is input hygiene only: it does not authenticate either venue or prove that both books describe the same contract specification. Regression coverage exercises normalization, blank/control-character rejection and normalized duplicate-venue detection.


## Bounded input — Dec 14, 2026

The pure depth walker rejects a book containing more than 5,000 levels per side before parsing individual entries. This bounds CPU and memory work for caller-supplied research payloads while leaving ordinary multi-level fixtures unaffected. The exact boundary (5,000 accepted; 5,001 rejected) is covered by regression tests. The cap is a defensive input limit, not a claim that any venue publishes 5,000 executable levels or that the supplied snapshot is authentic.


## Ancillary cost reserve (Dec 14)

The depth evaluator accepts an optional `other_cost_bps` estimate, applied to buy-leg notional after buy fee, sell fee and round-trip slippage. It is intended as a conservative aggregate reserve for caller-estimated funding, borrow, taxes, transfer or similar costs that are not independently sourced. The response exposes the assumption and quote-currency amount separately. The API rejects boolean/non-finite/out-of-range values and abstains when the reserve consumes the net edge. This is not a funding-rate, tax, borrow or settlement model; callers must not treat the field as verified venue cost data.

## Quote-currency precision preservation — Dec 15, 2026

The evaluator returns the raw finite quote-currency float for notionals, fees,
slippage, reserves and P&L instead of rounding those accounting values to a
fixed 12 decimal places. Fixed-decimal rounding could silently turn valid
small-notional instruments into zero (for example, a buy notional of 1e-15
and a positive net P&L of 1e-17), while the basis-point edge remained non-zero.
This broke cash-P&L/edge reconciliation and could mislead downstream sizing
or attribution.

The API now preserves calculation precision; presentation clients are
responsible for currency-aware display formatting. A regression test covers
sub-picounit quote values and recomputes net edge from the returned monetary
fields. This does not improve the accuracy of caller-supplied books or cost
assumptions and does not make the estimate executable.


## Partial-fill quantity precision — Dec 15, 2026

The depth walker accumulates executed quantity from each consumed level rather
than deriving it as `requested_quantity - unfilled_quantity`. IEEE-754
subtraction can erase a small but real fill when the requested quantity is
many orders of magnitude larger (for example, a request of `1e16` with one
unit available). The response now preserves the one-unit partial fill, its
VWAP and notional while keeping the request incomplete and reporting the
unfilled remainder. This is reporting correctness, not permission to execute
or extrapolate unavailable depth.


## Decision precision preservation — Dec 15, 2026

The API now preserves the unrounded finite gross-edge, estimated-cost and net-edge basis-point values. The decision gate already compared the unrounded net edge against the configured minimum; rounding the returned value to eight decimal places could therefore display `0.0` while returning `DEPTH_COMPLETE` for a very small positive edge. The response now exposes the same precision used by the gate. Consumers should format values for display without changing the raw API values used for audit/reconciliation. A regression covers a positive spread below the former rounding threshold. This is a numeric consistency fix, not a claim that such a spread is economically tradable after unmodeled costs or market frictions.
