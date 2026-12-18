# Dec 8 — timestamp-derived strategy suitability freshness

The strategy ranking function now accepts an optional timezone-aware ISO-8601 `observed_at` timestamp in its context. When supplied, the engine derives age using its own UTC clock and ignores the caller's `observed_age_seconds` assertion.

- Observations older than `max_data_age_seconds` abstain with `MARKET_DATA_STALE_OR_INVALID`.
- Timestamps more than 30 seconds in the future abstain with `MARKET_DATA_FRESHNESS_UNVERIFIED`.
- Naive, malformed, or missing timestamps fail closed with `MARKET_DATA_FRESHNESS_MISSING_OR_INVALID`.
- A timestamp within the allowed age window can proceed to the remaining suitability gates.
- For backward compatibility, callers omitting `observed_at` still use `observed_age_seconds`; this remains explicitly caller-asserted and is not trusted feed provenance.

Regression tests cover stale timestamp overriding a fresh caller age, future timestamp, naive/malformed timestamps, and a fresh timestamp overriding an excessively stale caller age.

This is a local decision-engine freshness improvement only. It does not authenticate exchange source, sequence numbers, clock synchronization, market session, or feed provenance. The API caller still needs a trusted server-side adapter before this can be treated as verified market data. No live feed, brokerage execution, paid provider, or external credential is introduced.
