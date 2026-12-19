---
name: market-data-engineering
description: "Use when designing market-data adapters, quote or candle ingestion, provider integrations, instrument normalization, market calendars, freshness checks, synchronized multi-venue observations, or replayable market-data pipelines for FinAI."
---

# Market Data Engineering

## Mission

Make every market observation attributable, time-aware, normalized and safe to reject. A syntactically valid quote is not necessarily current, authentic, tradable or executable.

## Required workflow

1. Identify the data product and its intended use: reference data, historical bars, trades, quotes, order book, corporate actions, fundamentals, derivatives chain, rates, FX, funding or borrow. Specify venue, instrument, currency, units, granularity and entitlement.
2. Define a typed provider-neutral schema before adding an adapter. Preserve source/provider, venue, canonical instrument ID, provider instrument ID, event timestamp, server receipt timestamp, timezone, sequence/version, bid/ask or OHLCV fields, currency, adjustment state and provenance.
3. Normalize instruments through an explicit instrument master. Handle venue-specific symbols, expiries, option strikes/types, contract multipliers, lot steps, tick sizes and currency. Never guess contract metadata from a ticker string.
4. Validate observations on the server: parse timezone-aware timestamps; reject or quarantine future observations; enforce age and cross-source skew limits; detect duplicates, out-of-order events, sequence gaps, crossed/negative markets, impossible OHLC relationships, zero/negative sizes and malformed units.
5. Separate exchange event time from server observation time. Use a trusted server clock for age policy and document clock-skew assumptions. Do not accept a browser-supplied VALID flag as evidence of source authenticity or freshness.
6. Model market sessions, exchange calendars, holidays, daylight-saving changes, auctions, halts and trading-status transitions. Missing data during a closed session is not equivalent to missing data during an open session.
7. Design explicit provider failure states: unconfigured, unauthorized, rate-limited, stale, disconnected, delayed, partial, malformed and unavailable. Retry transient failures with bounded backoff; avoid duplicate ingestion and thundering-herd retries.
8. Preserve raw source evidence or a deterministic replay fixture where permitted. Record transformations and adjustment policy. Never overwrite original observations with normalized values without retaining provenance.
9. Test stale/future timestamps, timezone ambiguity, duplicate and out-of-order events, sequence gaps, symbol remapping, market closures, provider timeout, reconnect and malformed payloads.
10. Expose data quality to downstream research and risk services. Downstream systems must be able to abstain with explicit reasons; do not silently backfill live prices with synthetic or stale values.

## Multi-venue and derivatives requirements

- Synchronized quotes require separate timestamped evidence for each venue/contract and an explicit skew bound; a caller boolean is insufficient.
- Arbitrage screening must account for depth, executable size, fees, spread, latency, venue permissions, funding, borrow, FX, settlement and fill risk before it can become an actionable estimate.
- Derivatives data must carry contract identity, expiry, strike, right, multiplier, tick/lot, exercise/settlement style and verified margin metadata when relevant. Missing critical metadata means abstain.
- Distinguish delayed public data, exchange-authorized real-time data and synthetic test fixtures in every UI/API/report.

## FinAI boundaries

No market-data API key, paid vendor, brokerage account or recurring spend is assumed. Keep adapters optional and the no-feed mode useful. Never promise a free feed is real-time, complete or permanently available. No adapter may place an order.
