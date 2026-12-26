# Correlation-aware portfolio volatility preview

FinAI exposes `POST /api/v1/portfolio-risk/correlation-preview` as a deterministic,
explicit-input risk diagnostic. It complements (does not replace) stop-risk,
gross-notional, issuer/sector and margin checks.

## Request contract

```json
{
  "positions": [
    {"symbol":"NIFTYETF","weight":0.35,"annualized_volatility":0.18},
    {"symbol":"GOLDETF","weight":0.15,"annualized_volatility":0.14},
    {"symbol":"CASH","weight":0.0,"annualized_volatility":0.0,"candidate":true}
  ],
  "correlations": {
    "NIFTYETF":{"NIFTYETF":1.0,"GOLDETF":-0.05,"CASH":0.0},
    "GOLDETF":{"NIFTYETF":-0.05,"GOLDETF":1.0,"CASH":0.0},
    "CASH":{"NIFTYETF":0.0,"GOLDETF":0.0,"CASH":1.0}
  },
  "max_annualized_volatility":0.20
}
```

Mark exactly one final position with `candidate: true` to obtain a candidate-included
NO_TRADE decision. A candidate marker on any earlier row is rejected with HTTP 422;
multiple markers are also rejected. This avoids silently treating a proposed trade as
an existing holding. Without a candidate marker, the endpoint reports current
portfolio volatility. Weights are signed fractions of equity; short weights are
negative. Volatility is an annualized fraction. Correlation rows must be complete,
symmetric, bounded and positive semidefinite. Invalid or incomplete matrices return
HTTP 422.

## Important boundaries

- This API does not fetch prices, estimate covariance, authenticate source data,
  or choose a lookback window. The caller must supply comparable point-in-time
  volatility and correlation estimates.
- The positive-semidefinite check rejects mathematically inconsistent matrices;
  it does not establish statistical reliability or stability under regime shifts.
- This is a preview only: it does not reserve risk atomically, create paper orders,
  or replace the paper ledger's stop-risk and exposure controls.
- No live brokerage route is added. The response explicitly reports
  `preview_only=true`, `orders_created=0`, and `live_execution=false`.
- The estimator is a covariance-based volatility diagnostic, not a tail-risk,
  drawdown, VaR/ES or guarantee of diversification.

The implementation intentionally uses standard-library Python only. A future
integration must source trusted returns, apply shrinkage/robust estimation and
time-window controls, then reserve correlated risk inside the same transaction
that enforces paper-order placement. No performance or predictive benchmark is
claimed. Unit and API regression tests cover the covariance calculation, invalid
matrices, candidate abstention and fail-closed candidate-marker placement.

## Request validation

Each position accepts only `symbol`, `weight`, `annualized_volatility`, and the optional `candidate` marker. Unknown keys (including common misspellings) are rejected with HTTP 422 rather than silently ignored. If supplied, `candidate` must be a JSON boolean; strings such as `"true"` are rejected rather than being interpreted as an existing holding. This keeps the candidate boundary explicit and fail-closed.

## Candidate freshness abstention (Dec 9)

The candidate-included volatility preview accepts an optional timezone-aware
`observed_at` timestamp and a bounded `max_data_age_seconds` (default 300s).
For backward-compatible requests, a missing timestamp is explicitly fail-closed:
the response is `NO_TRADE / MARKET_DATA_FRESHNESS_UNVERIFIED`. A timestamp older
than the limit returns `NO_TRADE / MARKET_DATA_STALE_OR_MISSING`. A naive or
more-than-30-seconds-future timestamp is rejected with HTTP 422. Non-finite,
boolean, non-positive or over-24-hour age windows are rejected. Existing-holdings-only
diagnostics remain available without a candidate timestamp and report freshness
as not applicable. Recent timestamps are labeled `RECENT_CALLER_ASSERTION`, never
as authenticated feed data.

This is a caller-observation freshness check, not feed authentication: the API
cannot prove who supplied the timestamp, the correlation window's point-in-time
alignment, or the statistical quality of the estimates. Production feed adapters
must attach server-observed timestamps and provenance. The preview still creates
no orders and does not reserve risk atomically.


## Historical return estimator (Dec 9)

`POST /api/v1/portfolio-risk/estimate-correlation` accepts 20–5,000 aligned
simple-return observations for 2–30 symbols. It calculates sample covariance
(`ddof=1`), annualized volatility and a correlation matrix after shrinking
off-diagonal covariance toward a diagonal target by a caller-selected intensity
in [0, 1]. The endpoint is dependency-free and rejects unequal lengths, non-finite
or boolean values, returns at/below -100%, duplicate normalized symbols and
invalid shrinkage/annualization settings.

This is an estimator over supplied returns, not a feed adapter: it does not
authenticate prices, adjust corporate actions, fill missing observations, select
a window or optimize shrinkage. The fixed intensity is a sensitivity parameter,
not a statistically learned optimum. It must not be interpreted as a forecast,
VaR/ES, validated trading edge or order gate. The existing correlation preview
can consume its volatility and correlation outputs, but atomic paper-order
reservation remains a separate integration requirement. No benchmark or
performance claim is made.


## Dec 9 candidate freshness API enforcement

The correlation preview API now applies the documented candidate freshness policy
rather than merely carrying the timestamp in the research estimator endpoint.
A proposed candidate without `observed_at` abstains with
`MARKET_DATA_FRESHNESS_UNVERIFIED`; stale data abstains with
`MARKET_DATA_STALE_OR_MISSING`. Recent timestamps remain caller assertions and
are not authenticated. Existing-holdings-only diagnostics do not require a new
candidate timestamp. Regression coverage includes missing/stale timestamps,
naive/future timestamps, boolean and non-finite age limits. This remains a
preview-only check and does not reserve risk or create orders.


## Dec 9 follow-up — estimator freshness-window validation

The historical-return estimator now rejects boolean, non-finite, non-numeric,
non-positive and over-24-hour `max_data_age_seconds` values consistently with
the correlation preview. Naive timestamps and timestamps more than 30 seconds in
the future return HTTP 422. This validation is deliberately separate from
statistical estimation: a timestamp is still caller-asserted and does not
authenticate the return series or establish point-in-time alignment.

Regression coverage was added for boolean values, NaN/infinities, numeric bounds,
naive timestamps and far-future timestamps. Exact-head CI is pending; no test
execution is claimed by the GitHub file-edit operation.


## Candidate marginal-volatility decomposition

The correlation preview now reports the existing portfolio's modelled annualized
volatility before a candidate, the candidate's standalone volatility exposure,
and the signed change in portfolio volatility after inclusion. A negative change
is labelled as modelled diversification, never as a safety guarantee; a positive
change quantifies the candidate's incremental volatility impact under the
caller-supplied weights, volatilities and correlation matrix.

This is a transparent decomposition of the same covariance calculation, not a
new estimator or trade authorization. It remains sensitive to stale, inaccurate,
unauthenticated inputs, regime changes, nonlinear derivatives and omitted
positions. It does not replace stop-risk, drawdown, gross/net exposure, margin,
liquidity or atomic paper-order controls. Candidate fields are null when no
candidate is supplied.


## Candidate breach attribution

When a candidate is supplied, the response now distinguishes the existing book's
pre-candidate limit state from a breach caused by adding that candidate:

- `existing_portfolio_limit_breached_before_candidate` reports whether the
  baseline holdings already exceed the configured volatility ceiling.
- `candidate_caused_volatility_limit_breach` is true only when the baseline
  was within the ceiling and the combined portfolio crosses it.
- `candidate_marginal_volatility_change_percent` expresses the signed change
  relative to baseline volatility. It is null when baseline volatility is zero,
  because a percentage change would be undefined.

The overall decision remains `NO_TRADE` whenever the combined book breaches
the limit. These fields explain attribution; they do not relax the guard or
authorize an order. Inputs remain caller-supplied and unauthenticated.
