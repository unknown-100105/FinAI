# Market-data provider options (informational)

**Snapshot date: 2026-12-18.** The API endpoint
`GET /api/v1/trading-intelligence/market-data/providers` exposes this catalogue
for the UI. It is deliberately informational: it performs no provider calls,
stores no secrets, and always reports `providers_configured=false` and
`live_market_data=false`.

| Provider | Public free offer | Freshness / quota | Free-plan licensing boundary | Official terms |
|---|---|---|---|---|
| Market Data | Free Forever | 100 credits/day; at least 24-hour delayed; one year of history | Pricing describes self-service plans as internal use; commercial display/redistribution is separately priced | https://www.marketdata.app/docs/account/plans/free-forever/ |
| Marketstack | Free Forever | 100 requests/month; EOD; up to 12 months of history | Commercial use appears on paid plans, not the free plan | https://marketstack.com/pricing/ |
| Alpha Vantage | Free API key | 25 requests/day for most datasets; real-time and 15-minute delayed US stock data are premium-only | Commercial use requires contacting sales; a free key is not a redistribution grant | https://www.alphavantage.co/support/api-key/ |

The Market Data free plan explicitly describes internal-use licensing and excludes
commercial redistribution; its commercial plan is separately listed:
https://www.marketdata.app/pricing/. Marketstack lists commercial use on Basic
and higher plans, not its Free plan:
https://marketstack.com/pricing/. Alpha Vantage says commercial use requires
contacting sales:
https://www.alphavantage.co/documentation/.

These are provider-published plan descriptions observed on 2026-12-18, not a
service-level guarantee or legal opinion. Re-check current quotas, endpoint
availability, regional restrictions, exchange entitlements, retention,
caching, licensing and redistribution rights before implementing an adapter.
A free key is still a credential and must remain server-side if a hosted
backend is introduced.

## Selection decision

- **₹0/no-key default:** retain local imported OHLCV and clearly labelled
  synthetic fixtures. This works without account creation, keys, external
  service availability or a data redistribution assumption.
- **Optional user-operated integration:** consider a provider adapter only
  after its current terms and intended use are reviewed. Respect quota and
  freshness in persisted metadata; never infer real-time availability from a
  successful HTTP response.
- **Not selected as a mandatory dependency:** all three options require keys;
  none is a universal real-time multi-asset feed on the advertised free offer.
  Marketstack's monthly quota is particularly small. Market Data and Alpha
  Vantage restrict real-time/intraday stock freshness on their free offers.
- **No assumed redistribution:** free API access does not imply a right to
  republish vendor data inside a multi-user FinAI deployment. The catalogue
  labels these plans as internal/personal or requires separate commercial
  confirmation. Do not persist, cache for third parties, display publicly or
  redistribute unless the exact provider agreement grants that use.
- **No silent fallback:** if a provider is missing, rate-limited, stale or
  unavailable, keep non-market functionality available and return an explicit
  unavailable/stale state. Do not substitute synthetic prices into a live view.

This registry is not an adapter, quote source, market-data license, commercial
redistribution grant, or verification that any user's account exists.
