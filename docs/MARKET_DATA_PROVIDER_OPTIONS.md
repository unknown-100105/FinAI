# Market-data provider options (informational)

**Snapshot date: 2026-12-18.** The API endpoint
`GET /api/v1/trading-intelligence/market-data/providers` exposes this catalogue
for the UI. It is deliberately informational: it performs no provider calls,
stores no secrets, and always reports `providers_configured=false` and
`live_market_data=false`.

| Provider | Public free offer | Important restriction | Official terms |
|---|---|---|---|
| Market Data | Free Forever; 100 API credits/day | At least 24-hour delayed data, standard endpoints, one year of history; no real-time or premium endpoints | https://www.marketdata.app/docs/account/plans/free-forever/ |
| Marketstack | Free; 100 requests/month | End-of-day data and one year of history; no intraday data | https://marketstack.com/pricing/ |
| Alpha Vantage | Free API key; 25 requests/day for standard usage | Real-time and 15-minute delayed US stock data are premium-only | https://www.alphavantage.co/support/api-key/ |

These are provider-published plan descriptions observed on 2026-12-18, not a
service-level guarantee. Re-check current quotas, endpoint availability,
regional restrictions, exchange entitlements, licensing and redistribution
rights before implementing an adapter. A free key is still a credential and
must remain server-side if a hosted backend is introduced.

## Selection decision

- **₹0/no-key default:** retain local imported OHLCV and clearly labelled
  synthetic fixtures. This works without account creation, keys, external
  service availability or a data redistribution assumption.
- **Optional user-operated integration:** consider a provider adapter only
  after its current terms and intended use are reviewed. Respect quota and
  freshness in persisted metadata; never infer real-time availability from a
  successful HTTP response.
- **Not selected as a mandatory dependency:** all three options require keys;
  their free plans are not suitable as a universal real-time multi-asset feed.
  Marketstack's monthly quota is particularly small. Market Data and Alpha
  Vantage restrict real-time/intraday stock freshness on their free offers.
- **No silent fallback:** if a provider is missing, rate-limited, stale or
  unavailable, keep non-market functionality available and return an explicit
  unavailable/stale state. Do not substitute synthetic prices into a live view.

This registry is not an adapter, quote source, market-data license, commercial
redistribution grant, or verification that any user's account exists.
