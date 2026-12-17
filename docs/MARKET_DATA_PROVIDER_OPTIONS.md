# Market-data provider options (informational)

**Snapshot date: 2026-12-18.** The API endpoint
`GET /api/v1/trading-intelligence/market-data/providers` exposes this catalogue
for the UI. It is deliberately informational: it performs no provider calls,
stores no secrets, and always reports `providers_configured=false` and
`live_market_data=false`.

| Provider | Public free offer | Freshness / quota | Free-plan licensing boundary | Official terms |
|---|---|---|---|---|
| Market Data | Free Forever | 100 credits/day; at least 24-hour delayed stocks/options; one year of history | Personal non-professional use only; redistribution is expressly prohibited on self-service plans, including APIs, exports and shared workspaces | https://www.marketdata.app/docs/account/data-policies/data-redistribution/ |
| Marketstack | Free Forever | 100 requests/month; EOD; up to 12 months of history | Commercial use appears on paid plans, not the free plan | https://marketstack.com/pricing/ |
| Alpha Vantage | Free API key | 25 requests/day for most datasets; real-time and 15-minute delayed US stock data are premium-only | Personal non-commercial use by default; any broader use needs written agreement, and no redistribution grant is assumed | https://www.alphavantage.co/support/api-key/ |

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


## Additional terms review — 2026-12-18

The current Market Data Terms of Service were last updated **2026-11-26**:
https://www.marketdata.app/terms/. The agreement limits self-service use to
personal, non-professional use, prohibits resale/retransmission/redistribution,
and says stored free-plan values must be deleted when the account closes.
The provider's redistribution policy was last updated **2026-10-23** and
explicitly includes exposing data through an app API, bulk exports, shared
workspaces and embedding recent data for others:
https://www.marketdata.app/docs/account/data-policies/data-redistribution/.

Additional operational restrictions include a single-IP limit, no account
sharing, and individual non-professional eligibility. These restrictions make
a user's personal free key unsuitable as a backend-wide FinAI feed or a
multi-user hosted dashboard data source. Do not proxy it through FinAI, share
credentials, cache values for other users, or use it to seed public fixtures.
Use the key only in a private, personal workflow if the account holder is
eligible and accepts the provider's terms. On account closure, delete stored
provider values and backups as required.

The provider's pricing page currently lists the Free Forever plan as 100 daily
API credits, 24-hour delayed stocks and options, one year of history and
standard endpoints; it does not include real-time or 15-minute-delayed data:
https://www.marketdata.app/pricing/. The separate plan-limits page also says
single-IP and redistribution restrictions apply:
https://www.marketdata.app/docs/account/plan-limits/.

**Decision for FinAI:** the zero-cost multi-user/demo experience must use
user-owned imported data with an appropriate license or synthetic fixtures.
A personal Market Data subscription is not a shared-service data entitlement.


Alpha Vantage's Terms of Service grant personal, non-commercial use unless a
different arrangement is agreed in writing. The provider's free-key page
advertises 25 requests/day for standard usage and unlimited requests for
verified open-source or educational projects, but that quota statement does
not itself grant commercial or redistribution rights. The terms define
commercial use broadly; verify eligibility and obtain written permission
before using data in a shared or commercial FinAI deployment:
https://www.alphavantage.co/terms_of_service/.
