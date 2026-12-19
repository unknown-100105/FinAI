# Trading Intelligence — initial technical-screening tranche

## Implemented
- Keyless API under /api/v1/trading-intelligence using caller-supplied OHLCV.
- GET /status, GET /strategies, POST /analyze.
- Screens: EMA20/50 trend, 20-bar momentum, 20-close mean-reversion z-score, preceding-20-bar breakout.
- Indicators: EMA20/50, RSI14, ATR14, momentum, z-score, per-bar realized volatility and trend/range regime.
- Quality gates: 50-bar minimum, timezone-aware chronological timestamps, timeframe freshness, OHLC validation and opposing-signal detection.
- ATR stop/target references and risk-budget quantity bounded by maximum position notional.
- React screen accepts candle JSON or explicitly synthetic 80-bar demo; shows source, indicators, candidates, risk sizing and NO_TRADE reasons.

## Local historical OHLCV dataset store

- Added a separate SQLite database at `data/market_data.sqlite3`, configurable with `FINAI_MARKET_DATA_DB`. It does not share the paper-trading ledger.
- The Trading Intelligence workspace can save and reload user-provided JSON/CSV-derived candle history. Synthetic demo data cannot be saved as a user dataset.
- Import validates a supported symbol, asset class and timeframe; 2–2,000 timestamped candles; timezone-aware timestamps; strict chronological order and uniqueness; finite bounded prices/volume; and internally consistent OHLC ranges.
- Dataset identity is deterministic from symbol, asset class, timeframe and the normalized candle checksum. Re-importing identical content is idempotent and does not create duplicate bars.
- Each dataset records source filename/label, import time, time range, candle count, content SHA-256, gap count and an explicit `USER_PROVIDED` source type. `live_data` is always false.
- Reload verifies the stored candle checksum before returning bars to the UI; the API refuses tampered datasets with HTTP 409. Regression tests mutate a persisted bar directly and prove the altered series is not returned for analysis. A checksum only detects changes after import; it does not authenticate the original vendor or prove the prices are correct.
- API: `POST /api/v1/trading-intelligence/market-data/import`, `GET /api/v1/trading-intelligence/market-data/datasets`, and `GET /api/v1/trading-intelligence/market-data/datasets/{dataset_id}`. Import request bodies are capped at 10 MB while streaming.
- This is a local research history store, not a real-time feed, exchange connector, corporate-action adjustment service, survivorship-safe point-in-time database or financial data vendor.

## CSV history import

The Trading Intelligence form accepts a user-supplied OHLCV CSV with one header
row and columns for timestamp/date, open, high, low, close and volume. A date-only
YYYY-MM-DD value is interpreted as UTC midnight; intraday timestamps must include
Z or an explicit UTC offset. Rows must be oldest-first, timestamps unique, prices
positive, volume non-negative and each OHLC range internally consistent. The
browser rejects malformed rows and more than 2,000 candles before analysis. An
uploaded file is marked USER_PROVIDED; it is never labeled as live data. The
existing backend request validation remains authoritative.

## Limitations
No live market/news/exchange feeds, broker integration, order creation or persistence. Scores are uncalibrated heuristics; movement proxy is not expected return. Zero costs are allowed but warned. Missing timestamps, stale/future data, insufficient history, opposing screens or costs overwhelming the proxy may trigger NO_TRADE. The OHLC technical scanner always abstains on OPTIONS because contract, expiry, strike, IV, Greeks, margin and settlement inputs are absent; the separate Options Lab accepts explicit contract assumptions and remains limited to European models. Pairs/statistical arbitrage, cross-exchange, basis/calendar/funding, market-neutral, event-driven and scalping remain research/provider-dependent.

## Technology rationale
Python aligns with existing FastAPI and deterministic calculations; no dependency added. Rust is deferred until measured performance/safety needs justify interoperability cost. React/TypeScript supplies UI. No inference model download.

## Tests
Catalog status, fresh trend screen, risk/notional caps, missing/stale/future timestamps, insufficient history, cost abstention, options abstention, OHLC validation, timestamp ordering/timezone, API routes and strict request schema.


## Historical backtesting tranche

- Added POST /api/v1/trading-intelligence/backtest for four technical strategies (trend following, momentum, mean reversion, breakout) on user-supplied chronological OHLCV candles.
- Signals are formed at bar close and entered at the next bar open; position sizing uses ATR risk and a notional cap. Stops/targets are checked against OHLC with stop-first handling when both trigger. Strategy exits are filled at the following open; end-of-sample positions are liquidated at the final close.
- Reports trade-by-trade gross/net P&L, fees, estimated slippage, win rate, gross profit factor, expectancy, max drawdown, exposure, average holding period, buy-and-hold comparison and an equity curve.
- The frontend can run a selected strategy backtest from the same candle input and displays metrics, curve and recent trades. Synthetic intraday demo timestamps now follow the selected timeframe interval.
- Futures and options are rejected by this OHLC-only backtest because contract multipliers, margin, expiry, settlement and derivatives execution are not modeled.
- Tests cover deterministic results, delayed fills, long/short, no-signal series, caps, costs, stop-first intrabar ambiguity, forced liquidation, malformed/nonfinite candles and API validation.

Limitations: no walk-forward/holdout, portfolio-level exposure, borrow/funding, taxes, dividends, corporate actions, liquidity/market-impact or contract-specific modelling yet. This is a research simulation, not a validated strategy or execution simulator.

## Expanding-origin walk-forward research tranche

- Added `POST /api/v1/trading-intelligence/walk-forward` with the backtest request fields plus `folds` (2–5, default 3) and `warmup_bars` (50–500, default 50).
- Splits the chronological candles into consecutive, non-overlapping out-of-sample windows. The configurable initial warmup determines the first test date; later folds use the immediately preceding 50 candles as indicator warmup. Each fold resets capital; the first signal can only enter on the first OOS bar's open. Fold boundaries are returned with first-entry/last-exit timestamps for review.
- Reports per-fold trades, return, win rate, profit factor, drawdown, exposure, costs and an OOS-window buy-and-hold benchmark; summary reports mean/median fold return, positive-fold rate, worst fold return/drawdown and aggregate trade/cost totals.
- Aggregate P/L and return explicitly use independent fold capital (initial capital multiplied by fold count); they are **not compounded portfolio returns**.
- This is rolling-origin evaluation of fixed rules, not model training or parameter tuning. It is a research diagnostic and does not replace holdout testing, walk-forward optimization, robustness/parameter sensitivity, multi-asset exposure modeling, borrow/funding, taxes, corporate actions, liquidity impact or realistic execution validation.
- Core Validation now includes `tests/test_trading_intelligence_walk_forward.py` for deterministic output, chronological boundaries, insufficient samples, parameter validation and API behavior.

## Execution and risk sensitivity research

- Added `POST /api/v1/trading-intelligence/execution-sensitivity` to compare one baseline backtest with 1–6 explicit scenario overrides.
- Each scenario may change only risk per trade, maximum position percentage, transaction-cost basis points or slippage basis points. Signal rules, candles, strategy and starting capital remain fixed.
- The response reports baseline/scenario metrics and deltas for net P/L, return percentage points, drawdown percentage points, costs and trade count. It does not rank scenarios or choose a best configuration.
- The endpoint reuses the historical backtest engine and its OHLC, timestamp, chronology, finite-number, risk and cost validation. Each variant runs on identical candles.
- Core CI includes deterministic engine and API tests for baseline parity, cost sensitivity, override bounds, duplicate names, unknown fields and response deltas.
- The React workspace exposes a small predefined sensitivity suite: half-risk, higher fees/slippage, doubled slippage and half position cap. Results are labelled research diagnostics.

**Interpretation boundary:** this tranche measures execution/risk assumption sensitivity only. It does not vary strategy entry/exit thresholds, perform hyperparameter optimization, establish statistical significance, or prove robustness. The same fixed strategy rules are evaluated on the same supplied sample, so these scenarios must not be treated as independent out-of-sample evidence.

## Multi-asset portfolio backtesting

- Added `POST /api/v1/trading-intelligence/portfolio-backtest` for 2–8 cash instruments across equities, ETFs, indexes, commodities, FX and crypto.
- Every instrument must provide 50–2,000 OHLCV candles on the same UTC-normalized timestamp grid and common timeframe. The API rejects duplicate symbols, misaligned sessions, derivatives without contract-specific models, and more than 8,000 total input candles.
- The supplied initial capital is split into equal, cent-denominated fixed sleeves; any rounding remainder is assigned to the last sleeve. Each sleeve reuses the existing single-instrument strategy/backtest engine with its own risk and notional caps.
- Portfolio equity is the sum of synchronized sleeve equity curves. The response includes aggregate return, drawdown, costs, win rate, profit factor, expectancy, exposure, equal-weight buy-and-hold comparison, per-instrument attribution and symbol-tagged trades.
- The React Trading Intelligence workspace includes a three-instrument synthetic demonstration, JSON import, configuration controls, aggregate equity curve, per-instrument results and recent trade attribution.

**Important boundary:** this is an equal-sleeve portfolio aggregation, not a shared-cash engine. Sleeves do not transfer cash, rebalance, model cross-asset correlation or enforce sector/concentration limits. Short P/L is simulated without borrow, collateral, margin or liquidation. Futures/options remain excluded. The result is research-only and must not be interpreted as a validated multi-asset execution strategy.


## Shared-cash multi-asset portfolio backtesting

- Added `POST /api/v1/trading-intelligence/shared-cash-backtest`. The earlier `portfolio-backtest` endpoint remains available as an equal-fixed-sleeve baseline.
- All instruments share one cash balance. Signals are formed at candle close and filled no earlier than the next candle open.
- Existing open stop-distance risk is deducted from the aggregate portfolio risk budget; the remainder is split equally across simultaneous long candidates. Each completed trade reports the actual quantity × stop-distance risk after cash/exposure pro-rating, not the larger pre-scaling allowance.
- Candidate quantities are scaled pro-rata against available cash and aggregate gross-exposure capacity. Peak exposure diagnostics include next-open fills before same-candle stop/target exits as well as close marks. `max_position_percent` is a per-symbol notional cap; the new `max_portfolio_exposure_percent` caps total gross long exposure.
- The first shared-cash mode is intentionally long-only and unlevered. Short signals are blocked and counted rather than assuming borrow or margin. Results include cash, gross exposure, open stop risk, blocked entries and per-symbol realized attribution.
- Positions are liquidated at the final close. Stop gaps can exceed the modeled risk budget. No margin, borrow, funding, taxes, corporate actions, dividends, liquidity or market-impact model is claimed.
- The React Portfolio Backtesting workspace now uses the shared-cash endpoint and exposes the portfolio exposure cap. The equal-sleeve endpoint remains available for baseline comparison.
- Core CI includes deterministic tests for shared cash, simultaneous-entry risk sharing, pro-rata exposure/cash constraints, short-signal rejection, strict schema, timestamp alignment and per-symbol attribution.

**Interpretation boundary:** this is a deterministic long-only research simulator using supplied OHLCV. It is not a broker simulator, derivatives engine, margin model, or evidence of future performance. Correlation-aware allocation and sector/issuer concentration controls remain outstanding.


### Shared-cash correlation and concentration diagnostics

- The shared-cash response now includes a symmetric Pearson correlation matrix over unadjusted close-to-close simple returns for the supplied sample. Constant-return series return null because correlation is undefined.
- Correlation is retrospective and descriptive only; it is not used to generate signals or allocate capital. No dividend/corporate-action total-return adjustment is applied.
- The equity curve reports a concentration Herfindahl-Hirschman Index (HHI) for active long exposure. Summary metrics include average/maximum HHI and maximum single-symbol exposure.
- The React workspace renders the correlation matrix and HHI summary. These diagnostics are not hard concentration constraints; sector/issuer limits and correlation-aware sizing remain outstanding.



## Portfolio drawdown kill switch

- Added optional `max_drawdown_percent` to `POST /api/v1/trading-intelligence/shared-cash-backtest`. The default is `0` (disabled) for backward compatibility; the Portfolio Backtesting UI defaults to a 10% research guard and permits 0–100%.
- The guard observes close-to-close marked portfolio equity and its running high-water mark. It is a portfolio-level stop condition, separate from per-position ATR stops.
- When the configured drawdown is reached, pending entries are cancelled, future strategy signals are no longer queued, and all open positions are scheduled for liquidation at the next available candle open. The response records trigger/flatten timestamps, flattening method, per-bar drawdown and whether the guard is active.
- If the threshold is reached on the final candle, remaining positions are liquidated at the final close and the exit reason identifies the end-of-data guard case. If no positions are open at trigger time, no liquidation is required.
- API validation rejects non-finite values and limits outside 0–100%. The default-disabled path is regression-tested for exact output parity.

**Risk boundary:** the guard is checked only at candle close, not on intrabar portfolio equity. A gap before the next open, exit slippage and fees can cause realized drawdown to exceed the configured threshold. This is a historical research control, not a real-time broker kill switch, guarantee, or production order-management control.



## Persistent paper-account drawdown guard

The historical shared-cash backtest guard is separate from the persistent
Paper Trading account guard. The latter stores its threshold, high-water equity,
last marked equity, drawdown and trigger latch in SQLite. It can be configured
through `POST /api/v1/paper-trading/risk/drawdown-guard` and evaluated with a
complete user-supplied mark set at `POST /api/v1/paper-trading/mark-to-market`.
When triggered, the account blocks new BUYs but permits SELLs only to reduce
existing holdings. The lock remains latched after positions are closed until
`POST /api/v1/paper-trading/risk/acknowledge` receives explicit confirmation.
Acknowledgement requires a flat paper account and resets the high-water mark
to current cash equity.

**Boundary:** the app does not fetch or schedule live marks. The user must supply
a positive price for every open symbol; the system rejects partial mark sets.
A manual mark is not a live quote, and the guard is not a real-time broker kill
switch or guaranteed liquidation mechanism. Manual pause remains stricter and
blocks both sides. Guard settings are local SQLite state and are not included
in portable account backups.



## Sector/issuer concentration and correlation-aware shared-cash allocation

- Shared-cash instruments may include optional sector and issuer metadata (up to 64 characters each). Values are normalized for grouping. Missing classifications are not inferred and do not participate in the corresponding group cap.
- Added max_sector_exposure_percent and max_issuer_exposure_percent (API compatibility default 100%). At each next-open execution, the engine measures existing group exposure plus all simultaneous candidate orders, applies the group cap pro-rata within each sector/issuer, then applies aggregate cash and gross-exposure scaling. The separate per-symbol cap remains in force.
- Added a positive-correlation risk penalty (0–1, default 0.5) and rolling lookback (20–252 return observations, default 60). Each candidate's initial equal stop-risk allowance is multiplied by 1 minus penalty times weighted-average-positive-correlation against currently held instruments and simultaneous candidates. Negative correlations are not rewarded. Correlations with fewer than 20 observations or zero variance are unavailable and ignored.
- No look-ahead: at a fill on bar t open, rolling correlations use only close-to-close returns known by bar t-1 close. The current bar close and all future candles are excluded from sizing. The separately displayed full-sample correlation matrix remains retrospective and diagnostic only.
- Responses include sector/issuer metadata coverage, configured limits, observed group maxima, per-instrument classifications and per-trade correlation/concentration scale factors. Equity-curve points include maximum marked sector and issuer exposure at each close.
- The Portfolio Backtesting UI exposes the caps, correlation penalty and lookback; the synthetic demo supplies explicit sector labels. User JSON may add sector and issuer per instrument.

**Interpretation boundary:** This is a transparent heuristic risk-budget shrinkage, not covariance optimization, a forecast of portfolio variance, or a guarantee of diversification. Correlation is unstable and sample-dependent. Caps can be enforced only for supplied and correct classification metadata; unknown classifications are deliberately not guessed. Group limits are evaluated at entry using next-open prices and may drift between marks. The simulator remains long-only, unlevered and research-only; it does not model taxes, corporate actions, borrow, derivatives, liquidity or market impact.



## Persistent paper-account sector and issuer concentration controls

- The SQLite paper ledger now persists user-supplied sector/issuer metadata and configurable maximum sector/issuer exposure percentages.
- API: `POST /api/v1/paper-trading/risk/concentration-limits` and `POST /api/v1/paper-trading/instruments/metadata`. Paper BUY payloads may include optional `sector` and `issuer` labels.
- Defaults are 100%/100% for backward compatibility; 0 disables a dimension. When a cap below 100% is active, every open position must have the corresponding classification before a new BUY is accepted. Missing classifications fail closed for BUY; SELLs remain available for risk reduction.
- Existing breaches after tightening a cap are reported, not forcibly liquidated. The guard uses the ledger's last simulated fill or user-supplied mark, not live market data. Metadata is manual and not exchange-verified; changing a classification while a position is open is blocked.
- Paper backup schema v3 preserves instrument metadata and concentration settings; schema v1/v2 remain importable. Legacy restore clears instrument labels, so positions must be reclassified before activating caps below 100%.
- This is a local paper-account safeguard, not a broker-side limit, market-data service or guarantee of liquidation. See `docs/LOCAL_SETUP.md` for request examples and `docs/AI_MODEL_TECHNOLOGY_MATRIX.md` for the wider model/technology scope.


## European options analytics — same- and multi-expiry (Dec 2, 2026)

- Added \`POST /api/v1/trading-intelligence/options/analyze\` for one-to-eight option and underlying legs, plus a supported/deferred strategy catalog in the options workspace.
- The deterministic Black-Scholes-Merton implementation supports European calls/puts with continuous dividend yield, user-supplied volatility and optional market premium. Each option leg may override the shared days-to-expiry input. It reports per-leg theoretical values, signed portfolio Greeks using each leg’s own expiry, entry cashflow/fees and a spot-scenario P/L curve.
- Recognizes long calls/puts, covered calls, protective puts, collars, same-expiry vertical spreads, straddles/strangles, iron condors and 1:-2:1 butterflies from the submitted legs. Generic combinations remain available as custom legs.
- Calendar and diagonal spreads are now recognized when a short nearer-expiry European option is paired with a long later-expiry option of the same type; equal strikes classify as calendar and different strikes as diagonal. The payoff curve is marked at the nearest expiry: expired legs use intrinsic value and later legs are repriced with remaining time using each leg’s unchanged user-supplied IV. At most two distinct expiries are accepted. This is a one-horizon mark-to-model scenario, not a path simulation or volatility-surface model. Ratio backspreads remain custom legs and require independent risk review.
- Added a dedicated Options Lab UI with leg editor, theoretical Greeks, model-vs-entry audit and expiry payoff curve.
- Core CI includes the options API/engine tests; the full Python regression workflow discovers the new tests.
- Calculations are keyless and use only user inputs. No market data, calibrated IV surface/skew, exchange lot metadata, broker quote, margin, American early exercise, assignment, taxes or settlement integration is implied. Later-expiry repricing holds each leg’s IV constant at the supplied value. Display-range extrema are not global max-profit/loss or margin requirements.



The general technical-signal scanner still abstains on OPTIONS candles because OHLC-only directional rules do not model option contracts. The separate Options Lab is now marked implemented_limited in the strategy registry: European same-expiry valuation/payoff is available, while contract validation, margin, assignment and settlement remain external.


## Dec 2 — Explicit market and strategy registry

Added keyless `GET /api/v1/trading-intelligence/catalog` and the typed Trading Intelligence UI registry.

- Separates eight asset/market families: listed equities, ETFs, index benchmarks, commodities, FX, crypto, futures and options. Each entry distinguishes directly tradable instruments from benchmark/index levels and lists the metadata needed before sizing or execution.
- Registers long-term, position, swing, intraday, scalping, trend, momentum, mean-reversion, breakout, pairs/statistical arbitrage, cross-exchange, calendar/basis/funding, market-neutral, hedging, event-driven, IPO/new-listing and multi-leg options coverage.
- Every strategy has supported asset classes, horizons, implementation status, prerequisites and a risk disclosure. Status definitions distinguish implemented rules, limited workflows, research-only candidates, provider-dependent capabilities and deferred work.
- The UI now shows market instrument types, contract/data prerequisites, strategy status, styles, horizons and risk disclosures. The endpoint is static metadata; it does not create a signal or imply a provider is connected.
- `EPO` remains undefined and is explicitly not treated as a proprietary instrument acronym. Equity, IPO/new listing and options remain separate categories.

Safety boundary: live brokerage execution, real-time arbitrage and scalping execution are explicitly false/disabled in the registry. Cross-venue and event-driven entries require synchronized/source-verified providers. Futures sizing remains blocked without contract multipliers, tick value, margin, expiry and settlement. Calendar/diagonal options have a limited European nearest-expiry mark-to-model workflow; constant per-leg IV, no path simulation, and no American exercise/assignment/margin/settlement are modeled.

Core regression adds contract tests for all eight market families, strategy/style referential integrity, risk disclosure coverage and disabled execution flags. This registry is a coverage map, not evidence of profitability, suitability or production readiness.


## Dec 2 — Multi-market scanner and shared candidate risk budget

Added POST /api/v1/trading-intelligence/scan and a dedicated React scanner workspace.

- Accepts 2–10 instruments with 50–500 timestamped OHLCV candles each. Optional higher-timeframe candles must use a strictly higher timeframe; an opposite or absent higher-timeframe direction forces NO_TRADE rather than overriding the base screen.
- Ranks the existing deterministic trend, momentum, mean-reversion and breakout screens using their heuristic score. Scores remain uncalibrated and are never described as probabilities.
- Applies a maximum active-position count and a shared risk/notional budget. The preliminary selected basket divides both requested budgets equally, then recalculates each candidate size under its allocated share.
- Computes Pearson correlation only from overlapping caller-supplied close-to-close returns with at least 20 aligned observations. A candidate at or above the configured positive-correlation threshold is blocked against already selected candidates. Negative correlation is not penalized. Missing alignment or zero variance is reported as NOT_COMPARABLE rather than guessed.
- Every candidate exposes its individual analysis, higher-timeframe state, data-quality status, ranking score, portfolio-selection decision, correlation evidence and explicit NO_TRADE reasons.

The scanner is keyless and accepts user-provided or clearly labeled synthetic candles. Event/news context is explicitly unavailable because no verified event provider is configured. Existing holdings are not inferred by default: the API accepts an optional caller-supplied exposure snapshot, and the UI can load the local paper-account snapshot. If no snapshot is supplied and concentration caps remain at 100%, the shared budget covers only the proposed candidate basket. When a cap below 100% is configured, missing holdings or classifications fail closed. Correlation is a historical concentration heuristic, not covariance optimization or a guarantee of diversification. No live quotes, order-book data, brokerage execution, taxes, borrow, market impact or market-data feed are connected.

The scanner UI defaults to a synthetic four-market sample, labels it as synthetic, permits user JSON input, and displays the portfolio gates and abstention reasons. It does not create paper or live orders.


## Dec 2 — Scanner portfolio exposure and drawdown guard

The multi-market scanner now accepts caller-supplied current gross exposures, candidate sector/issuer labels, portfolio drawdown state and an explicit kill-switch flag.

- max_sector_exposure_percent and max_issuer_exposure_percent are applied to existing supplied market value plus the proposed candidate notional, including earlier selected candidates in the same scan.
- If either concentration cap is below 100%, the caller must explicitly supply existing_exposures (use an empty array to declare no current holdings) and complete classifications for every existing holding and candidate in the constrained dimension. Unknown exposure is not treated as zero; it fails closed.
- max_drawdown_percent is disabled at 0. When enabled, current_drawdown_percent is mandatory and reaching or exceeding the threshold abstains all candidates. An active kill_switch_active also blocks all candidates.
- The response records global portfolio controls, per-candidate projected sector/issuer exposure, and concentration/risk-control block counts. The scanner never reads the paper ledger, marks holdings to market, fetches feeds or creates orders; all exposure and drawdown inputs are manual caller assertions.
- The React scanner exposes the caps, drawdown and kill-switch controls plus an optional existing-exposure JSON editor. The default remains permissive (100% concentration caps, drawdown guard disabled, kill switch off) for backward compatibility and demonstration; production-like use must supply accurate holdings and current drawdown.
- Core regression covers kill switch, threshold boundary, missing drawdown, missing holdings, incomplete classifications, candidate classification and concentration rejection.

**Boundary:** This is a deterministic pre-trade research gate over user-supplied snapshots, not a broker-side kill switch, live portfolio integration, automatic liquidation, or guarantee that exposures remain within limits after prices move.


### Scanner → local paper-account snapshot integration

The scanner workspace now has a **Load paper-account risk** action. It reads the existing local paper portfolio and control endpoints, then fills account equity, open-position gross market values and their user-supplied sector/issuer labels, configured concentration caps, drawdown state and the kill-switch input. A paused paper account or triggered drawdown guard loads as a blocked scanner state. The user can still edit the snapshot before scanning. Paper marks remain simulated or user-supplied; this does not connect to a broker or a live portfolio.


## Dec 2 — Paper-trade journal and attribution

Implemented on the completion branch:
- Journal entries group one symbol's local simulated fills and preserve immutable fill snapshots, so a paper-account reset does not erase review history.
- Each entry captures strategy ID, setup, thesis, entry/exit reasons, emotional state, lesson, optional 1–5 review rating and up to eight tags.
- Open entries can be updated with later SELL fills; the journal reports OPEN, PARTIALLY_CLOSED or CLOSED state and derives realized P/L from linked SELL fills.
- Attribution groups closed journal entries by strategy, setup, exit reason and tag. It reports win rate, average/total realized P/L, profit factor, fees, turnover and unlinked sell-order coverage.
- API: GET/POST /api/v1/paper-trading/journal, GET /api/v1/paper-trading/journal/{id}, POST /api/v1/paper-trading/journal/{id}/update, GET /api/v1/paper-trading/attribution, and GET /api/v1/paper-trading/journal/export.
- The React Paper Trading workspace now includes a journal editor, fill linker, journal history, strategy attribution table and a separate journal export.

Boundaries:
- Only simulated paper fills can be linked; live broker orders are not imported.
- Attribution follows the ledger's average-cost realized P/L and user-selected order grouping. If multiple strategies are traded in the same symbol concurrently, manual grouping can misattribute results.
- The journal backup is separate from the paper-account backup. Both should be exported for a complete local handoff.
- Metrics are descriptive, not calibrated strategy edge, tax-lot accounting or broker reconciliation.


### Journal CI evidence (implementation head 3da9444)

The journal/API/UI implementation was verified on code head \`3da9444d88c0acff92dcdaf81e87e2e6dceba6df\`:
- Core Validation: [run 46882742558](https://github.com/unknown-100105/FinAI/actions/runs/46882742558) — backend 465 passed, hybrid RAG 40 passed, frontend production build passed, Windows launcher parse passed.
- Full Python Regression: [run 46882742639](https://github.com/unknown-100105/FinAI/actions/runs/46882742639) — 686 passed, 3 warnings in 11.97 s.
- Research Schema / STAIR: [run 46882742379](https://github.com/unknown-100105/FinAI/actions/runs/46882742379) passed.
- Concept Bottleneck: [run 46882742365](https://github.com/unknown-100105/FinAI/actions/runs/46882742365) passed.
- Knowledge Substrate: [run 46882742630](https://github.com/unknown-100105/FinAI/actions/runs/46882742630) passed.

The next commit only refreshes this documentation evidence; it does not alter journal/runtime code.


## Dec 2 — Persistent rule-based trading alerts

Implemented and integrated into the Trading Intelligence workspace:

- SQLite-backed alert rules share the local paper database file selected by `FINAI_PAPER_DB`, using independent `trading_alerts` and `trading_alert_events` tables. Existing paper-account tables and restore/export payloads are not modified.
- Rules support one symbol with an `AT_OR_ABOVE` or `AT_OR_BELOW` threshold and an optional label. At most 100 rules may be active at once; cancelled and triggered history is retained.
- `POST /api/v1/trading-intelligence/alerts/evaluate` accepts an explicit positive price, timezone-aware ISO-8601 observation time and provenance (`user_provided` or `synthetic_demo`). It evaluates only active rules for that symbol.
- A rule triggers once on the first mark already meeting its threshold or on a false-to-true threshold crossing. Re-arming retains the previous mark as a baseline; the condition must first become false and then true before it can trigger again.
- Per-rule timestamps must advance monotonically. A stale/repeated mark rejects the entire symbol batch before any rule is changed. Trigger events store the exact price, threshold, timestamp, source and trigger reason.
- API also exposes list, re-arm and cancel operations. The React Trading Intelligence workspace displays rule state and recent trigger history and allows manual mark evaluation.

**Data/execution boundary:** no quote polling, market-data adapter, scheduler, push notification, email/SMS delivery, broker connection or order submission is implemented. The mark is only as reliable as the user's supplied source and timestamp. This is a local alert-rule ledger, not a real-time exchange alert service.

### Exact-head verification — code head `2930a4c7a8a4478030b804ada5d7db98e55e5176`

- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46894070298): backend/keyless **471 passed, 2 warnings**; hybrid RAG **40 passed**; frontend production build and Windows launcher parsing passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46894070275): **692 passed, 3 warnings in 10.67 s**.
- [Research Schema Checks](https://github.com/unknown-100105/FinAI/actions/runs/46894070120), [Concept Bottleneck Research](https://github.com/unknown-100105/FinAI/actions/runs/46894070083), and [Knowledge Substrate Research](https://github.com/unknown-100105/FinAI/actions/runs/46894070135): all passed.

An initial core run caught a test-only numeric string formatting assumption (`24900` versus `24900.0`); the assertion was corrected to compare numeric value. The final code head above passed all five workflows. Existing dependency/collection warnings remain unrelated to alert behavior.


## Paper-fill alert integration

- Every newly committed simulated paper fill submits its fill price and ledger timestamp to the local alert store as provenance `paper_fill`. Only active rules for that symbol are evaluated.
- Idempotent order replays are explicitly skipped, so retrying a client order ID cannot create a duplicate alert observation or trigger event.
- The paper order remains committed if alert evaluation is rejected because an alert has a newer observation timestamp or the auxiliary alert store is unavailable. The API returns `SKIPPED`/`UNAVAILABLE` separately from the successful fill status.
- Existing SQLite alert event tables are migrated to accept the new provenance while preserving prior user/synthetic event history. The public mark endpoint still rejects caller-supplied `paper_fill`; only the paper-order path emits it.
- The Paper Trading workspace reports triggered alert counts after a fill; the Alerts workspace identifies `PAPER_FILL` in event provenance.

**Boundary:** this is fill-driven local simulation integration, not a quote feed. Alerts still do not poll markets, evaluate stops between fills, send push/email/SMS notifications, or place broker orders. Paper fill prices are entered simulation values and must never be presented as live market marks.


## Paper-account mark-to-market alert integration

- A successful complete-set `/api/v1/paper-trading/mark-to-market` request now evaluates price rules for each marked open symbol using the ledger's persisted mark timestamp and `user_provided` provenance.
- The portfolio mark transaction remains atomic. Alert evaluation is best-effort per symbol after that commit; a stale alert baseline or unavailable alert store is returned as `SKIPPED`/`UNAVAILABLE` and does not roll back portfolio marks.
- The Portfolio risk-control UI reports the number of alert triggers and any per-symbol evaluation skips. Together with paper-fill evaluation, this connects both local simulated fills and explicit portfolio marks to the same persistent threshold rules.

**Boundary:** marks remain manually entered prices, not live data. No scheduler, quote polling, notification delivery or brokerage execution is added.


## Pairs / statistical-arbitrage research lab — Dec 2, 2026

The Trading Intelligence workspace now includes a separate Pairs Research Lab and the keyless endpoint POST /api/v1/trading-intelligence/pairs/analyze.

- Accepts two distinct, timestamped OHLCV legs with exactly aligned UTC timestamps; each leg has 60–500 bars. The selected cash-like asset class and timeframe are explicit.
- Fits an OLS regression of log(A) on log(B) only on the first 40–400 calibration bars. It estimates the residual mean/standard deviation and AR(1) persistence/half-life from that calibration window.
- Freezes alpha, beta, residual mean and standard deviation, then evaluates the remaining minimum 20-bar holdout without refitting. It reports the current residual z-score, holdout diagnostics, indicative hedge ratios and two-leg costs.
- A calibration-only Engle–Granger two-step residual ADF test is run through statsmodels (constant in the first-stage log-price regression, AIC lag selection, MacKinnon p-value/critical values). A p-value strictly below 0.05 is required; a non-rejection, unavailable dependency or invalid numerical result returns NO_TRADE.
- A LONG_SPREAD or SHORT_SPREAD research candidate is emitted only when the residual crosses the configured entry threshold, Engle–Granger rejects the no-cointegration null at 5%, beta is positive and stable under the split-window sensitivity gate, AR(1) persistence is mean-reverting, the estimated half-life fits inside the holdout, timestamps are fresh/regular, and the simple convergence proxy clears a 1.25x cost buffer. Otherwise it explicitly returns NO_TRADE with reasons.
- Per-leg transaction cost and slippage inputs are interpreted as round-trip basis points; pair costs sum both legs. The convergence figure is a first-order log-spread diagnostic, not an expected return.

**Important boundary:** the strategy registry remains research_only. The Engle–Granger p-value is a single-pair, calibration-sample test, not proof of a stable economic relationship or profitability. Batch `/pairs/discover` now applies Benjamini–Yekutieli false-discovery-rate correction to a predefined 2–25-pair family; single-pair `/pairs/analyze` remains unadjusted. Point-in-time universe construction, rolling parameter stability, Johansen system test, formal Chow/CUSUM/Bai–Perron break test, borrow/locate verification, funding, margin, tax, market impact or legging-risk model remain outstanding. The paired backtest remains a simplified simultaneous-fill simulation and never creates orders. Irregular timestamp gaps, stale/future data, mismatched bars, unstable variance, non-positive hedge ratios, failed cointegration inference and costs that overwhelm the proxy block a candidate. No live feed or broker is used.


## Paired statistical-arbitrage holdout backtest

POST /api/v1/trading-intelligence/pairs/backtest adds a single-pair, research-only holdout simulator. It freezes the OLS log-price hedge ratio, residual mean and standard deviation estimated from the calibration window, then calculates holdout z-scores without refitting. A signal observed at candle close is filled at the next candle open; strategy exits use the same next-open rule, while any position still open at the end is liquidated at the final close.

The simulation requires an explicit short_borrow_available: true assumption before it will open either spread direction. A user-supplied annualized borrow-rate assumption is charged against the short leg's notional and actual elapsed timestamps. Fees and slippage are charged on entry and exit as basis points of gross pair notional. It reports closed trades, gross/net P&L, fees, slippage, borrow, win rate, net profit factor, marked drawdown, exposure and an equity curve. The fixed-beta pair is traded one at a time with a notional equal to current research equity.

**Important limits:** the Engle–Granger residual ADF test is now run on calibration bars only, but one pair's p-value is not proof of a stable economic relationship or profitability. No correction for testing a universe of pairs is applied yet. The simulator assumes both legs fill simultaneously at the next open, uses a fixed hedge ratio and calibration normalization, has no intrabar fills, margin/collateral, verified short locate, taxes, dividends, corporate actions, market impact, venue rules or legging risk. Borrow availability is a user assumption only. The backtest does not create orders and does not validate profitability. Pairs remains research_only.

## Pairs calibration hedge-ratio stability gate — Dec 2, 2026

The pairs diagnostic now fits two additional OLS coefficients on the first and second chronological halves of the calibration window. The later holdout is not used in this sensitivity check. Symmetric relative beta drift is measured against the mean absolute split-window beta:

- Up to 25%: STABLE.
- Above 25% through 50%: CAUTION warning; the diagnostic may continue if its other gates pass.
- Above 50%, or a beta sign/zero crossing: UNSTABLE and explicit NO_TRADE.
- If either half cannot support OLS: UNAVAILABLE and fail-closed NO_TRADE.

The response includes both split-window coefficients, drift, thresholds and status. The paired holdout backtest consumes the same gate and opens no simulated trades when it is unstable or unavailable. The React Pairs Research Lab displays the split coefficients and thresholds.

**Method boundary:** this is a lightweight coefficient-stability sensitivity check, not a Chow test, CUSUM, Bai–Perron procedure, Engle–Granger/ADF/Johansen test, cointegration p-value, or proof of a structural break. The 25%/50% cutoffs are transparent engineering guardrails, not statistically calibrated critical values. They require independent out-of-sample calibration before any strategy suitability claim. No dependencies, market feeds or orders are added.


## Pair-universe discovery and multiple-testing control

`POST /api/v1/trading-intelligence/pairs/discover` accepts 2–25 pairs from one asset-class/timeframe/source universe. It runs the existing calibration-only Engle–Granger test for each pair, then reports both Benjamini–Hochberg (BH) and Benjamini–Yekutieli (BY) adjusted p-values. **BY is the candidate gate** because it is conservative under arbitrary dependence between pair tests; BH is shown only as a comparison. A candidate is forced to `NO_TRADE` when its BY-adjusted value is not strictly below the requested false-discovery-rate level (default 5%).

The request rejects duplicate unordered pairs, mixed asset classes/timeframes/sources, invalid family sizes and invalid q-levels before analysis. All pairs must use the same calibration-bar count. If any pair test is invalid/unavailable, or fewer than two valid p-values remain (for example, statsmodels is unavailable), the entire family fails closed: no partial subset is adjusted and no pair is emitted as a candidate. No partial results are committed or persisted.

**Selection-bias boundary:** the tested pair universe must be specified before inspecting results. FDR adjustment cannot correct a universe assembled after repeatedly searching the same data, survivorship bias, non-stationarity, misspecified regressions, unmodeled common factors, or market/execution risks. This is a research screen only; no live data, orders, borrow verification, margin or profitability claim is provided.


### Reproducible pair-universe manifest

Batch discovery returns two SHA-256 identifiers:

- `membership_sha256` hashes normalized unordered pair membership plus asset class, timeframe and source label. It is unchanged when pair order or leg orientation changes.
- `request_sha256` hashes the normalized universe, FDR q-level and complete pair inputs. Pair-family order is normalized while each pair's leg orientation is preserved. The digest changes when candle data, parameters, orientation or q-level changes.

The UI labels the provenance `USER_SUPPLIED_UNVERIFIED`. These digests identify submitted inputs; they do **not** prove pre-registration, point-in-time index membership, source authenticity or universe completeness. A genuine point-in-time universe still requires a trusted historical constituent source and independently recorded selection timestamp; neither is configured in this keyless tranche.


Batch discovery now captures one timezone-aware UTC evaluation clock before analyzing any pair and passes that same instant to every pair test. The response exposes `analysis_as_of`; the value is included in `request_sha256` because freshness classification depends on the evaluation time. A fixed clock can be supplied to the engine for deterministic replays. The public API uses its server clock and returns it for audit.


## Fixed-midpoint HAC parameter-stability test — Dec 3, 2026

Pairs diagnostics now include a calibration-only joint Wald test of equal intercept and slope across the pre-specified midpoint of the calibration window. The regression uses a centered log-price regressor, a second-half indicator and their interaction. A joint two-restriction Wald test is evaluated with Newey–West HAC covariance; the lag count is `floor(4*(n/100)^(2/9))`, bounded to `1..n//4`. The response reports the chi-square statistic, p-value, sample size, split index/timestamp, HAC lag count, package version and null hypothesis.

A p-value below 0.05 adds `HEDGE_RATIO_BREAK_EVIDENCE` and forces `NO_TRADE`, including in the paired holdout backtest. An unavailable or invalid test also fails closed. The existing 25%/50% split-window beta-drift thresholds remain a separate sensitivity warning/gate; they are not p-values.

**Assumptions and limits:** this is one pre-specified midpoint test, not a search for an unknown break date. HAC covariance is a small-sample approximation and does not guarantee correct inference under non-stationary regressors, omitted factors, heavy tails or severe regime changes. It is not a Chow test with classical iid errors, CUSUM, Bai–Perron multiple-break procedure or a proof that no break exists when p is above 0.05. No breakpoint selection, p-value calibration, market-power study or profitability evidence is claimed. Pairs remains research-only.


The discovery table now shows the fixed-midpoint HAC Wald p-value and gate beside the Engle–Granger/BY family result. A `NO_BREAK_EVIDENCE` result is explicitly not treated as proof of stable parameters; the engine exposes that limitation in its warning list and disclaimer.


The paired backtest now consumes the same HAC parameter-stability gate as the diagnostic endpoint. `BREAK_EVIDENCE`, `UNAVAILABLE` or `INVALID` prevents simulation entries, and the backtest response/UI includes the test result so the abstention is inspectable. The regression test isolates this gate by stubbing only the Engle–Granger result; the other backtest controls remain active.


HAC p-values are returned at the underlying floating-point precision rather than rounded to eight decimal places. The API flags a numeric zero as `p_value_underflow`; the UI renders values below its display precision as `< threshold` rather than showing a misleading exact `0.000000`.


## Paper-ledger risk-budget preview — Dec 3, 2026

`POST /api/v1/paper-trading/risk-budget/preview` connects the deterministic candidate allocator to the current local paper ledger snapshot. It reads the ledger's latest simulated/user-marked equity, drawdown guard and enabled/paused state; candidates are then sized against a shared stop-distance budget. The caller must explicitly supply existing open stop-risk because paper positions do not persist stop prices. A paused or drawdown-latched simulator forces `NO_TRADE`.

This is a **preview only**: it creates zero orders and does not alter the ledger. The existing paper-order commit path is not yet conditioned on this preview, so it is not an atomic order-entry risk guarantee. Equity/drawdown can be stale until all open symbols receive user-supplied marks. Stop-distance risk omits gap/slippage tail risk, correlations, margin, borrow, tax and instrument multipliers. Keep paper trading distinct from brokerage execution; live execution remains disabled.


### Stop-execution cost reserve in risk sizing

The portfolio risk-budget candidate accepts optional `stop_execution_cost_bps` (default `0`). When supplied, the allocator reserves `stop_price × multiplier × bps / 10,000` per unit on top of the entry-to-stop price distance before sizing. This reduces units rather than treating a stop fill as guaranteed at the trigger price. It is intentionally separate from `estimated_cost_bps`, which is deducted from expected edge; callers should not count the same fee twice. The value is caller-estimated and is not venue-authenticated. It does not model gaps, market impact, partial fills, taxes, FX conversion or liquidity.


## Optional margin-aware portfolio sizing — Dec 6

The standalone risk-budget endpoint now accepts an optional shared `available_margin_amount` plus per-candidate `initial_margin_per_unit`. When supplied, the deterministic allocator constrains candidate units by stop-risk, per-position notional, shared new-notional and shared caller-supplied margin, in net-edge ranking order. Missing shared margin budget with a margin-bearing candidate fails closed. Outputs expose estimated and remaining margin, and candidates that cannot fit one quantity step abstain.

This is an assumption-based sizing ceiling, **not** an exchange margin engine: no venue contract master, span/portfolio offsets, maintenance margin, collateral haircuts, currency conversion, expiry/settlement or margin-call simulation is implied. Candidates that omit margin metadata are not constrained by this optional budget. See [TRADING_RISK_MARGIN_BUDGET.md](TRADING_RISK_MARGIN_BUDGET.md).

Regression coverage: shared margin exhaustion, ranked allocation, missing budget and invalid/non-finite values. Exact-head CI must pass before this tranche is called tested.


## Task-based model selection endpoint (Dec 7)

Added `GET /api/v1/trading-intelligence/model-selection` and a deterministic-first task selector. The default `BALANCED` profile is labeled **Recommended / Best for Me**. Supported task categories cover deterministic risk sizing, signal-processing technical screening, statistical volatility estimation, constrained portfolio optimization, isolated causal/graph research, evidence-grounded multilingual explanation, and robust statistical anomaly research.

The selector is intentionally separate from the trading strategy registry. Risk sizing cannot be delegated to an LLM. Hosted multilingual generation is only selected for the explanation task when the caller indicates provider availability; the endpoint does not perform inference and caller-declared availability is not a health check. Offline mode never selects remote inference. See [DETERMINISTIC_FIRST_MODEL_SELECTION.md](DETERMINISTIC_FIRST_MODEL_SELECTION.md).

Regression tests: `tests/test_model_selection.py`. No performance/accuracy/resource benchmark is claimed; no local model is downloaded and no live execution is enabled.


## Correlation input overflow handling

The correlation screening boundary treats integer-to-float overflow the same as any other malformed numeric input. Extremely large integer coefficients or thresholds now raise a controlled validation error instead of leaking an uncaught `OverflowError` into an HTTP 500 response. This is input validation only: the correlation matrix remains caller-supplied, must be symmetric/PSD, and requires point-in-time provenance before risk use.


## Correlation-aware volatility contribution diagnostics

`POST /api/v1/trading-intelligence/portfolio/correlation-risk` now returns a covariance-style component decomposition in addition to total annualized portfolio volatility:

- Each position includes signed component volatility contribution and its percentage of total portfolio volatility. Hedge positions may have negative contributions; percentages therefore need not all be positive.
- `gross_standalone_volatility` is the sum of absolute weighted standalone volatilities.
- `diversification_ratio` is gross standalone volatility divided by portfolio volatility. It is `null` for a zero-volatility portfolio rather than emitting an undefined/infinite value.
- `component_contributions_sum_to_portfolio_volatility` is a numerical decomposition invariant, not a quality score.

This remains a diagnostic over caller-supplied weights, annualized volatilities and a complete PSD correlation matrix. It is not a holdings feed, covariance estimator, authenticated data service, order reservation, or execution gate. Inputs must share compatible point-in-time horizons; missing provenance or stale inputs must be resolved upstream before relying on the result.

## Arbitrage quote-evidence admission (Dec 9)

The strategy suitability ranker no longer treats `synchronized_quotes_valid: true` as sufficient evidence. Cross-venue, calendar, basis and funding arbitrage candidates must include exactly two `quote_evidence` records. Each record carries `venue`, `contract_id`, positive `bid`/`ask` with `ask >= bid`, and a timezone-aware `observed_at` timestamp. Both quotes must be within `context.max_data_age_seconds`; their timestamp skew must not exceed `context.max_quote_skew_seconds` (default 2 seconds). Cross-venue candidates require distinct venue identifiers; calendar candidates require distinct contract identifiers.

This is a conservative data-quality gate, not an execution guarantee: caller-supplied records are not cryptographically authenticated, sizes/depth/fees/funding/borrow/latency and venue trading permissions are not established by this check. The ranker still returns a review candidate only; paper-order and portfolio risk gates remain separate. Missing or invalid quote evidence produces `NO_TRADE`.

 
### Arbitrage quote identity hardening

Each of the two quote snapshots must now include an explicit `underlying_id`, in addition to venue, contract identifier, bid/ask and timestamp. The two legs must refer to the same underlying before cross-venue, calendar, basis or funding screening can proceed. This prevents a superficially fresh/synchronized pair of unrelated instruments (for example BTC and ETH) from being treated as an arbitrage relationship.

This is still caller-supplied identity, not a trusted instrument master. It does not prove economic equivalence, contract conversion ratio, deliverable, settlement currency, order-book depth, executable size, fee schedule, borrow/funding availability or fillability. Missing or mismatched identity forces `NO_TRADE`.


## Executable top-of-book arbitrage sanity gate (Dec 10)

The quote-evidence gate additionally requires at least one displayed direction to cross: buy at one leg's ask and sell at the other leg's bid must produce a positive gross spread. Two fresh, synchronized, same-underlying quotes that do not cross now return `NO_TRADE / ARBITRAGE_NO_EXECUTABLE_CROSS_SPREAD`, even if a caller supplies a positive expected-edge estimate. Either leg orientation may provide the positive spread.

This is only a top-of-book sanity check. It does not establish available size/depth, fees, funding/borrow, latency, queue priority, venue permissions, partial fills or net profitability; those must be modeled before any execution decision. Suitability remains review-only and does not authorize paper or live orders.


## Depth-, fee- and size-aware arbitrage admission (Dec 10)

The review-only arbitrage gate now requires each quote snapshot to include bid/ask displayed sizes and a fee estimate in basis points. The candidate must state a positive desired quantity and a non-negative slippage estimate. At least one buy-ask/sell-bid direction must have sufficient displayed size on both legs and a positive spread after both venue fee estimates and candidate slippage. Missing cost/depth fields, insufficient size, or costs that erase the spread force explicit NO_TRADE reasons.

This is still a conservative top-of-book admission check, not a fill simulator: sizes may disappear, fee tiers/rebates may differ, slippage is supplied rather than inferred from depth, and funding, borrow, latency, queue priority, partial fills, transfer/settlement, taxes and venue permissions are not established. No order is submitted or authorized.


## Arbitrage ranking economics are quote-derived

The two-leg quote admission gate now carries its validated executable economics into
candidate ranking. For each direction it computes buy-at-ask / sell-at-bid gross
spread, subtracts both leg fee estimates and the supplied conservative slippage
estimate, and checks the requested quantity against the corresponding ask/bid
displayed sizes. The best depth-qualified positive net direction supplies the
candidate's reported gross edge, estimated costs and net edge. Caller-provided
generic `expected_edge_bps` and `estimated_cost_bps` cannot inflate or replace
those quote-derived values for arbitrage styles.

This closes a ranking/evidence mismatch; it does **not** turn top-of-book evidence
into a fill guarantee. Displayed depth can disappear, fee inputs remain caller
supplied, and no depth-walk, market impact, funding/borrow, latency, queue,
partial-fill, venue permission, settlement or authenticated feed model is claimed.
The ranker annotates a request-local copy and does not mutate caller-owned input.


## Dec 10 CI correction — quote-derived arbitrage values

The quote validator's derived gross/net bps were previously calculated after the ranker's initial economics selection. As a result, the displayed rank could still use caller-declared edge/cost values even when valid quote-derived values had been computed. The ranker now applies validated quote economics only after the two-leg quote gate succeeds. If quote evidence fails (including insufficient displayed depth or costs erasing the spread), the result displays zero gross edge, zero estimated cost and zero net edge rather than presenting caller claims as validated market evidence. A rejected quote also does not receive a duplicate generic net-edge rejection reason; its specific quote-evidence reason is authoritative.

The regression suite already asserts the representative BTC-USD fixture: buy at 100, sell at 101, 100 bps gross, 2 bps combined fees, 98 bps net, and caller input immutability. The displayed-depth regression separately requires `ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT`. This remains a caller-supplied top-of-book research gate, not authenticated feed data or a fill guarantee.



## Depth-aware arbitrage suitability

Cross-venue, calendar, basis and funding candidate quote records may now include
both full `asks` and `bids` arrays (each level is `[price, quantity]` or
`{price, size}`). When both venue records include these arrays, the suitability
gate invokes the shared deterministic order-book walker for both possible
directions. It uses full-depth VWAP, requires both legs to fill the requested
quantity, subtracts both venue fee estimates plus candidate slippage, and
ranks only the best positive net direction. The response exposes the selected
direction, depth mode, gross/net edge and buy/sell VWAP.

If one quote contains depth and the other does not, the candidate abstains;
malformed or insufficient depth never falls back to the more optimistic
top-of-book estimate. Existing callers that supply no depth arrays retain the
legacy top-of-book size check and are explicitly labelled
`TOP_OF_BOOK_ONLY`. A caller should prefer full depth.

This is still a screening calculation on caller-supplied, unauthenticated
snapshots. It does not model queue position, cancellation races, latency,
market impact beyond caller slippage, fees that vary by tier, funding/borrow,
cross-currency conversion, hedge legging or actual fills. The output is not an
order instruction or an executable arbitrage guarantee. Live feeds and broker
execution remain disabled/unconfigured.


## L1/L2 order-book snapshot consistency gate

When both venue records provide full depth, the first ask and bid levels must match the corresponding top-of-book ask and bid in the same quote record (within a tiny floating-point tolerance). A mismatch returns `NO_TRADE / ARBITRAGE_TOP_OF_BOOK_DEPTH_MISMATCH`; malformed or empty depth returns `ARBITRAGE_ORDER_BOOK_DEPTH_INVALID`. The evaluator does not silently choose whichever representation is more favorable. Regression tests cover mismatched snapshots and matching mapping-based depth levels.

This is an internal consistency check, not source authentication: both L1 and L2 may still be stale, fabricated, or captured from the wrong instrument/sequence. Trusted adapters must bind both views to the same venue, instrument, sequence number and observation timestamp before supplying them.


### L1 cross classification precedes L2 completeness

When full-depth data is present, the ranker first checks whether either top-of-book direction has a positive gross spread. If neither direction crosses, it returns `ARBITRAGE_NO_EXECUTABLE_CROSS_SPREAD` without allowing an incomplete depth ladder to mask the more fundamental absence of an edge. Only a positive L1 cross proceeds to depth completeness and VWAP execution-size checks. If the L1 cross exists but the requested quantity cannot be filled on both legs, the result is `ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT`. When depth is supplied, best bid/ask levels must still match L1; mixed snapshots fail closed.


## Explicit single-leg options strategy coverage

The suitability registry distinguishes long call, long put, short call, short put and cash-secured put from multi-leg structures. These identifiers are admitted only in an options asset context, with derivative contract metadata and option-leg metadata explicitly verified upstream. Regime-fit values are qualitative ranking priors, not option valuation or probability estimates. The payoff/Greeks engine and a trusted contract source remain responsible for leg economics, expiry, exercise/assignment, multiplier, margin and settlement. Missing verification forces NO_TRADE; a suitable result is only a review candidate.


## Single-leg and covered-option suitability collateral gates

The deterministic suitability ranker now requires explicit portfolio evidence in
addition to verified contract and option-leg metadata:

- Short calls, covered calls, protective puts and collars require
  `underlying_coverage_valid: true`.
- Short puts and cash-secured puts require `cash_secured_valid: true`.
- Missing or false evidence returns `NO_TRADE` with a strategy-specific reason.

These are upstream attestations, not a custody/holdings or collateral verification
service. The caller must derive them from an authoritative portfolio snapshot;
the ranker does not infer share coverage, cash availability, broker buying power,
margin offsets, assignment exposure or settlement. A candidate passing these
gates is only suitable for human review and never authorizes an order. The API
does not currently authenticate these booleans, so production integration must
bind them to server-side portfolio state before relying on them.


## Dec 10 — options collateral suitability gates

Short calls, covered calls, protective puts and collars require an explicit `underlying_coverage_valid` portfolio-evidence flag before review. Short puts and cash-secured puts require `cash_secured_valid`. The suitability layer does not authenticate these flags or fetch broker balances; production integration must derive them from the server-side paper/live portfolio ledger and trusted contract metadata. Missing evidence yields `NO_TRADE`. Registry tests that expect review eligibility now supply the relevant evidence explicitly; tests without it continue to assert fail-closed behavior.


## Realized attribution diagnostics extension

The closed-trade attribution response now includes per-group and portfolio expectancy per trade, average net winner, average net loser, and gross profit factor. A missing gross-loss denominator is represented explicitly as `UNDEFINED_NO_GROSS_LOSSES` (rather than infinity or a fabricated finite ratio); a group with no wins/losses reports null for the corresponding average. These are descriptive realized-trade statistics, not a forecast, causal attribution or proof of strategy skill. They inherit the input trade rounding and provenance limitations above. Regression tests cover mixed winners/losers and the zero-loss denominator case.


### Distribution and cost diagnostics

The attribution summary also reports the median realized net P&L and average recorded cost per closed trade, both overall and per group. Median is less sensitive than the mean to a small number of extreme outcomes; it is descriptive and does not replace tail-risk analysis. Empty samples return null distribution/cost-per-trade values. Costs are the costs already recorded by the producing engine and are not independently re-estimated.


### Correlation preview: existing breach attribution

When a candidate preview is requested while the existing portfolio already exceeds the volatility ceiling, the preview still returns `NO_TRADE`, but its reason is now `EXISTING_PORTFOLIO_VOLATILITY_LIMIT`. The candidate-caused flag remains false unless the baseline was within the limit and the candidate-inclusive portfolio crosses it. This is attribution for a caller-supplied covariance snapshot only; it does not reserve order capacity or authenticate market data.


### Funding-arbitrage instrument compatibility gate

Funding-rate arbitrage is only eligible for `crypto` or `futures` contexts. Equity, ETF, index, commodity and FX contexts fail closed with `FUNDING_ARBITRAGE_REQUIRES_FUNDING_INSTRUMENT`; a pair of recent quotes cannot establish that an instrument has a funding mechanism. This is a taxonomy guard, not a funding-feed integration: actual funding schedules, rates, contract identity, borrow, margin, fees, settlement and executable liquidity remain upstream requirements. The `crypto`/`futures` allow-list only permits further review; it does not itself approve a trade.


## Realized trade-path diagnostics (research accounting)

The closed-trade attribution response additionally reports cumulative realized
P&L path drawdown, maximum consecutive net-loss count, ending cumulative
realized P&L, and an explicit `INPUT_SEQUENCE` ordering label. These metrics
consume the trade sequence exactly as supplied; callers must provide a
chronological sequence if they want chronological interpretation. The
drawdown starts from zero cumulative realized P&L, not account equity or
portfolio NAV. It excludes open positions, deposits/withdrawals, financing,
unrecorded costs and mark-to-market exposure. It is therefore a descriptive
closed-trade path diagnostic, not maximum portfolio drawdown, VaR, a risk
limit, causal attribution or evidence of strategy skill. Empty samples return
zero path drawdown and zero loss streak.


## Dec 11 follow-up — per-group realized path attribution

Trade attribution now reports the same descriptive realized-P&L path diagnostics within each symbol, strategy or side group: maximum peak-to-trough drawdown on that group's supplied subsequence, maximum consecutive net losses, ending cumulative realized P&L, and `INPUT_SEQUENCE` ordering basis. This makes the group diagnostics usable for comparing where realized gains/losses accumulated without confusing them with whole-account equity drawdown.

The calculation preserves each group's relative order from the input sequence. Callers must provide chronologically ordered closed trades for time-ordered interpretation. Group path drawdowns are not additive and must not be summed to obtain portfolio drawdown. Open positions, external cash flows, financing and omitted costs remain outside this closed-trade summary. No causal skill or predictive edge is inferred.

### Concurrent paper stop-risk reservation regression

A concurrency regression now races two independent SQLite ledger instances against the same persisted stop-risk budget. Each proposed BUY adds INR 60.10 of fee-inclusive stop risk; with a INR 100 budget, only one transaction may commit. The test checks the final ledger snapshot and order count, ensuring the losing transaction leaves no partial position/order state. This relies on SQLite transaction-level serialization (BEGIN IMMEDIATE), not a process-local mutex. It is a paper-ledger invariant only; no broker or cross-process deployment guarantee is implied.

## Funding-arbitrage carry evidence gate

`funding_arbitrage` now requires two funding observations in addition to synchronized, size-aware cross-venue quote evidence. Each funding observation must identify the exact quote venue and contract, carry a timezone-aware fresh timestamp, and provide a finite funding rate in basis points per interval plus the interval length in hours. The two intervals must match; their observation times must be within the configured quote-skew tolerance. The candidate must declare an integer `funding_horizon_intervals` from 1 through 1,000.

The convention is explicit: a positive funding rate is paid by longs to shorts. For BUY venue A / SELL venue B, expected carry is `(rate_B - rate_A) × horizon_intervals`; the reverse route uses the opposite sign. The resulting carry is added to quote-derived gross edge before fees and slippage are deducted. The response exposes `arbitrage_funding_edge_bps` separately from quote gross edge and costs. Missing, stale, mismatched, or non-comparable funding evidence returns `NO_TRADE`; caller-declared generic edge is never used as a fallback.

This is still a research suitability estimate, not a realized funding forecast or executable arbitrage. Funding schedules can change, payments depend on venue rules, mark/index calculations, position notional and holding through the settlement timestamp. Borrow, collateral, conversion, transfer, withdrawal, latency, venue default, liquidation, funding caps/floors and actual fills are not modeled. Quote/funding payloads are caller-supplied and unauthenticated. No live data or orders are created.


## Arbitrage quote-freshness policy — Dec 13, 2026

When timestamp evidence is supplied (and always when `require_quote_timestamps=true`), both venue observations must be present, timezone-aware, no older than the configured age limit, and within the configured cross-venue skew. **Any observation later than the evaluation clock is rejected** with `QUOTE_TIMESTAMP_IN_FUTURE`; there is no 30-second future grace period. This avoids treating a quote that has not yet been observed at evaluation time as fresh.

The evaluation clock and quote timestamps are still caller-supplied in this research primitive. The rule does not authenticate venue clocks, prove atomic snapshots, or establish feed provenance. Production adapters must attach server-observed receipt times and authenticated source/sequence metadata; do not expose a client-controlled `now` value as a trusted execution clock. Timestamp absence remains backward-compatible only when no timestamp evidence is supplied and freshness is not required. Supplying only one leg's timestamp fails closed.


## Two-venue depth API — research-only boundary

POST /api/v1/trading-intelligence/arbitrage/two-venue-depth exposes the existing deterministic depth walker to the application API. Both venue observations are mandatory and timezone-aware; the server supplies the evaluation clock rather than accepting a client-controlled clock, preventing a caller from backdating stale quotes. The endpoint validates bounded depth levels and fee/slippage assumptions, then returns gross edge, estimated costs, net edge and an explicit NO_TRADE reason when timestamps, depth or net edge fail.

This endpoint accepts caller-supplied order-book levels only. Its response labels the source CALLER_SUPPLIED_UNVERIFIED_ORDER_BOOK, sets live_market_data=false and broker_execution=false, and marks the result RESEARCH_ONLY. It does not authenticate venue timestamps, synchronize exchange clocks, guarantee atomic cross-venue snapshots, model queue position/latency/market impact, or submit orders. A fresh caller timestamp is not proof of a fresh or authentic market feed. The endpoint is therefore a usable API integration for fixture/research data, not a live arbitrage monitor or execution path.


The request also names the instrument and both venues; identical venue identifiers are rejected case-insensitively. These labels make the comparison auditable but are caller assertions, not venue identity authentication.


## Dec 13 — strict future-dated quote rejection

The strategy suitability arbitrage gate now rejects every quote whose observation
timestamp is later than the evaluator's UTC clock. The prior 30-second future
grace was inconsistent with the separate order-book freshness policy and could
admit a quote that had not yet been observed. Such candidates return
`NO_TRADE / ARBITRAGE_QUOTE_FUTURE_TIMESTAMP`. A regression supplies a quote
one second in the future and asserts fail-closed behavior.

The evaluator still uses its process clock and caller-supplied timestamps;
this does not authenticate source clocks or receipt times. Production adapters
must supply server-observed receipt timestamps and authenticated venue/sequence
provenance. This remains suitability screening, never order authorization.


## Unicode-safe concentration grouping

Risk-budget exposure-group identifiers are NFC-normalized before whitespace and case normalization. Control, formatting (including bidi and zero-width), surrogate, and line/paragraph separator code points are rejected rather than silently removed. This prevents canonically equivalent names from splitting into distinct buckets and avoids invisible formatting in identifiers. Group identity still depends on trusted upstream classification; this validation does not authenticate an issuer or sector mapping.


## Portfolio risk input hardening — candidate instrument identifiers

The standalone risk allocator now requires candidate symbols to be text rather than coercing arbitrary JSON values with `str()`. It applies NFC normalization, trims surrounding whitespace, uppercases the identifier, enforces a 1–24 character bound, and rejects Unicode control, formatting, surrogate and line-separator characters. This prevents values such as booleans/containers or invisible formatting from becoming plausible-looking instrument keys in risk output.

Regression coverage is in `tests/test_risk_budget_symbol_validation.py`. This is identifier hygiene only: it does not validate a symbol against an exchange instrument master, establish venue-specific tick/lot rules, or authenticate market data. Symbols remain caller-supplied.


## Numeric overflow guard for order-book depth (Dec 14)

The shared depth walker now checks each level notional and the running notional
after multiplication/addition. Finite positive price and quantity inputs can
still overflow IEEE-754 binary floating-point arithmetic; previously that could
propagate infinity into VWAP and downstream edge/P&L diagnostics. The walker
now raises a validation error rather than emitting non-finite derived values.

Regression cases cover both a single price-times-size overflow and overflow
during multi-level accumulation, using correctly price-sorted levels. This is
numeric input hardening only; it does not improve source authenticity, depth
availability, execution realism or arbitrage profitability.


## Market-regime numeric safety follow-up (Dec 14)

- Regime trend and volatility diagnostics now compute log returns by subtracting log prices rather than dividing raw prices first. This avoids ratio overflow/underflow for finite positive prices.
- If the derived endpoint trend or annualized volatility is still non-finite (for example, an extreme but finite endpoint price ratio), the diagnostic returns `NO_TRADE / NON_FINITE_DERIVED_METRIC` with no numeric metric values.
- Regression coverage includes a finite `1e-308` to `1e308` endpoint range.
- This is a numerical safety guard for a descriptive heuristic. It does not calibrate regimes, validate thresholds across assets/timeframes, authenticate data or turn a regime label into a trade signal.
- Code commit: `ee673f7a5115383b7eb0aac4116728ea63df3024`; test commit: `41ea02ed49dbf51dd7c44a2b93a7e7242844a3bb`. Exact-head Actions lookup currently returns no push or pull_request runs; verification is pending.


### Dec 14 — ancillary cost reserve in two-venue depth research

The research depth evaluator and API now accept an explicit `other_cost_bps` reserve for costs not represented by per-leg fees or round-trip slippage. It is charged against buy notional and included in both net-edge screening and estimated quote-currency P&L; the response reports it separately. Intended examples include caller-estimated funding, borrow, taxes or transfer charges. No such costs are inferred from market data or instrument metadata. The feature is fail-closed for invalid numeric inputs and tested for both positive residual edge and cost-erased NO_TRADE outcomes. Exact-head CI is required before verification.


## Arbitrage cost reserve breakdown

The research-only two-venue depth endpoint accepts separate caller-estimated basis-point reserves for funding, borrow, tax and transfer costs, in addition to the legacy `other_cost_bps` reserve. Each component is charged against buy-leg notional; the combined ancillary reserve is capped at 10,000 bps and is deducted from both net edge and estimated quote-currency P&L. Responses expose each component amount and the combined assumption so users can inspect which reserve consumes the apparent spread.

These values are **not** exchange schedules or independently calculated liabilities. Funding intervals/rates, borrow availability, tax jurisdiction, transfer routes and settlement costs must be supplied from validated sources before any real-world interpretation. Missing or inaccurate assumptions can reverse the result. The endpoint remains caller-supplied-data research only; it does not create orders, authenticate venues, or establish executable arbitrage.

### Dec 14 — ancillary arbitrage cost reconciliation regression

Added a cash-flow identity regression for the explicit funding, borrow, tax, transfer and miscellaneous reserves. It checks that the sum of the five separately reported quote-currency reserves equals their combined basis-point assumption on buy notional, and that the resulting net cash P&L reconciles to net edge after both leg-specific fees and round-trip slippage. Additional cases reject boolean coercion for each component and reject an aggregate reserve above 10,000 bps even when each individual component is in range.

This is accounting consistency for caller estimates, not validation of actual tax, borrow, funding, transfer or venue schedules. The checks are committed and require exact-head CI before verification.



## Options strategy classification guard — Dec 15

The four-leg **iron condor** label is reserved for the standard equal-unit,
single-expiry structure: long put wing < short put < short call < long call,
with identical absolute contract units (quantity × multiplier) on every leg.
Unequal ratios or mixed expiries remain `custom_multi_leg` rather than being
given a misleading named-strategy label. The payoff engine still computes the
supplied legs; the classification is deliberately conservative. This does
not validate exchange margin, assignment, liquidity, or broker contract rules.


## Dec 16 — primary-market instrument taxonomy separation

- The market taxonomy now treats ordinary listed cash shares and IPO / primary-market offerings as distinct instrument domains. EQUITY contains CASH_SHARE; the new non-directly-tradable PRIMARY_MARKET category covers IPO offerings and new-listing allocations with offer-band, prospectus, subscription, allotment, listing-date, lock-up and use-of-proceeds metadata.
- The existing IPO diligence strategy is now attached to PRIMARY_MARKET rather than EQUITY and remains limited to user-supplied prospectus fields; this change does not claim allocation access, official filing ingestion or a listing signal.
- Added tests/test_trading_primary_market_taxonomy.py and included it in the Core Validation pytest selection.
- Verification status: code, regression and CI wiring committed. Exact-head GitHub Actions must pass before this tranche is called CI-verified.
- This is a taxonomy/API catalogue correction, not a new trading capability. EPO remains unresolved and is not reinterpreted.


## Dec 16 — journal expectancy and payoff diagnostics

Paper-trade attribution groups now expose average winning trade, average losing trade, expectancy per closed journal entry, payoff ratio (only when both winners and losers exist), and an explicit `SMALL_SAMPLE` warning below 30 closed entries. These are deterministic summaries of user-linked paper fills and the existing average-cost realized-P/L method. A missing denominator is returned as `null`, not infinity or a fabricated zero.

The metrics do not include unrealized P/L, account-NAV drawdown, capital-time weighting, financing, borrow, dividends, FX conversion or an independently verified benchmark. The 30-trade marker is a conservative display warning, not a statistical significance threshold. Small samples must not be treated as evidence of strategy edge; no trade recommendation or live order is generated.


## Dec 17 — API-level suitability circuit-breaker enforcement

- The single-strategy suitability endpoint now accepts strict kill_switch_active, current_drawdown_percent and max_drawdown_percent inputs and passes them into the shared deterministic gate.
- The compare endpoint applies the same kill-switch and inclusive drawdown checks to every candidate. It also now treats event context as available only when its timestamp is present and within the configured freshness window (including the existing 30-second future-clock tolerance), rather than trusting the caller's availability boolean.
- Added API regressions for kill switch, drawdown exactly at threshold, stale event evidence during comparison and rejection of integer-as-boolean kill-switch input.
- These are caller-supplied controls and timestamps; they are not authenticated account-state or trusted event feeds. The endpoint remains research-only and never creates orders. The kill switch must be sourced from trusted server-side state before production use.
- Status: implementation and regression tests committed; exact-head GitHub Actions verification pending.



## Attribution numeric-overflow guard — Dec 17

Trade-level attribution now rejects a finite-input profit-factor or group-contribution division when the derived IEEE-754 result is non-finite. Finite trade records can still produce an infinite ratio when a positive numerator is divided by a subnormal loss denominator; returning that value would make JSON output non-portable and could be mistaken for an unbounded performance statistic. The engine raises a validation error instead of emitting Infinity/NaN. Regression coverage uses finite extreme values and asserts fail-closed behavior.

This is numeric serialization safety, not evidence of strategy performance. Inputs remain realized closed-trade records with the provenance and sequencing limitations described above.


## Chronological model-validation split utility (Dec 18, 2026)

`trading_intelligence.validation` now provides deterministic expanding-window folds and a separate final-holdout reservation helper.

- Folds are positional, expanding and chronological; no random shuffle is performed.
- An explicit embargo interval is excluded between each fold's training end and validation start.
- A final holdout is returned as a contiguous suffix separate from research observations.
- Counts and bounds are strictly checked (including rejection of booleans masquerading as integers).
- Regression coverage: `tests/test_walk_forward_validation.py`.

**Evidence boundary:** this is a reusable partitioning primitive, not a complete walk-forward strategy evaluation. It does not fit models, tune parameters, purge overlapping labels automatically, compute fold metrics, or prove strategy robustness. Callers must define labels/holding-period embargo, keep the final holdout untouched, and report costs and data provenance. It must not be presented as a validated trading result until an evaluator is wired to it and exact-head CI passes.


## Chronological evaluation harness (Dec 18, 2026)

The new `trading_intelligence.evaluation` module connects the existing chronological split primitives to a caller-supplied fit/evaluate function:

- `evaluate_walk_forward` calls the evaluator once per expanding fold with only that fold's training prefix and validation block. The final holdout is not accessed.
- It validates consistent metric names and finite numeric values, preserves undefined metrics as null, and reports the unweighted fold mean and population standard deviation.
- `evaluate_final_holdout` is a separate explicit call that passes the research prefix and final contiguous suffix to the evaluator once.
- Results are labelled `RESEARCH_ONLY` and `HOLDOUT_EVALUATED_NOT_CERTIFIED`; neither status means a strategy is validated.

Tests: `tests/test_chronological_evaluation.py` covers callback boundaries, embargo separation, fold summaries, null metrics, explicit holdout invocation, and invalid/non-finite metric output.

**Important limitations:** the harness is generic and does not yet adapt the OHLC backtest engine's warm-up, pending-order and position lifecycle semantics to fold boundaries. Callers must freeze strategy choices before the final holdout, purge overlapping labels, select a horizon-appropriate embargo, include realistic fees/slippage/latency, and establish point-in-time universe/corporate-action integrity. A final holdout inspected repeatedly is no longer an untouched holdout. No performance or trading-edge claim is made.


### Dec 18 — evaluation harness CI fixture correction

The initial CI run for the callback-based chronological evaluation harness found two test-fixture errors, not a split-engine defect. The final-holdout rejection case was exactly sufficient under the contract and is now one observation short. The second expanding fold correctly trains on indices 0–51 and validates 54–63 when the first validation block is 42–51 and embargo is two observations. The implementation retains half-open ranges and expanding windows. The correction is recorded in the scope matrix; exact-head Actions must pass before this tranche is CI-verified.


## Dec 18 — explicit forward-label purging in chronological evaluation

- `evaluate_walk_forward` now accepts a non-negative `purge_bars` argument. It adds the requested label-overlap purge to the existing embargo, reports both values and the combined excluded gap, and keeps all ranges half-open.
- `evaluate_final_holdout` now removes a trailing research suffix of `purge_bars` observations before invoking the evaluator, while leaving the final holdout suffix unchanged. The returned `purged_range` makes the omitted observations auditable.
- Boolean and negative purge sizes are rejected. Existing behavior is unchanged when the default purge is zero.
- Tests cover combined purge/embargo boundaries, final-holdout separation and invalid purge inputs.
- This is a caller-configured safeguard: the caller must know the forward-label horizon and set a sufficient purge. It does not infer label overlap, prevent upstream feature leakage, integrate the OHLC order/position lifecycle, or establish point-in-time universe integrity. Holdout status remains `HOLDOUT_EVALUATED_NOT_CERTIFIED`.
- Exact-head CI is required before verification is claimed; no local test execution is claimed.


### Walk-forward exclusion audit fields

Each `evaluate_walk_forward` fold now reports `excluded_range` as a half-open positional interval `[train_end, validation_start)`, alongside the caller-configured `embargo_bars` and `purge_bars`. This makes the combined gap independently inspectable rather than requiring a consumer to reconstruct it from global settings. Regression coverage asserts the exact range. The fields describe positional observations only; they do not infer the semantic label horizon or establish upstream feature availability.


## API numeric-type boundary hardening — 2026-12-18

- All Trading Intelligence Pydantic request models inherit a shared pre-validation guard that rejects JSON booleans in finite-float financial fields. Python's bool-is-an-int relationship must not allow `true`/`false` to silently become numeric risk, capital, fee, price, volatility, quantity, or exposure values.
- Explicit boolean controls (for example kill switches and feature flags) remain boolean fields; strict integer controls retain their own validation.
- Backtest API regressions exercise capital, risk percentage, position cap, transaction fees and slippage. This is input-type integrity, not a replacement for domain-specific bounds, venue metadata or risk validation.


## Direct backtest OHLCV type integrity — 2026-12-18

- The HTTP request schema already rejects JSON booleans for OHLCV fields. The backtest engine is also callable directly by research code, so it now independently rejects boolean open/high/low/close/volume values before Python's `float(True/False)` coercion can turn them into prices or volume.
- Added direct-engine parameterized regressions for all five OHLCV fields. This is a defensive input-integrity check; it does not authenticate market data, establish source provenance, or validate point-in-time universe membership.


## Entry-bar volume participation cap — 2026-12-18

- The OHLC backtest now caps simulated entry quantity by a configurable `max_volume_participation_percent` (default 10%, range strictly above 0 through 100%) of the entry candle's reported volume, in addition to stop-risk and equity-notional limits.
- A zero-volume entry candle cannot create a fill. Each closed trade reports entry-bar volume and realized participation percentage.
- This is a conservative candle-volume ceiling, not a full liquidity simulator: it does not infer order-book depth, intrabar volume curves, queue priority, partial fills, spread, market impact, or exit-bar liquidity. Volume units must match the instrument's quantity units.
- The setting is exposed on the `/backtest` and inherited `/walk-forward` request schemas. Existing callers that omit it receive the 10% default.
- Live execution remains disabled; results remain research calculations on caller-supplied bars.


### Direct-engine numeric type safety (Dec 18, 2026)

The OHLC backtest library now rejects JSON/Python booleans for every numeric sizing/cost setting (`initial_capital`, `risk_percent`, `max_position_percent`, transaction costs, slippage and maximum volume participation) before float conversion. This protects direct Python callers as well as the HTTP schema from `True`/`False` silently becoming `1.0`/`0.0`. It does not validate economic correctness or market-data provenance.


## Direct backtest payload boundary hardening — 2026-12-18

The OHLC backtest library is callable directly by Python research code, independently of the FastAPI/Pydantic request schema. Its boundary now rejects non-mapping payloads, non-text symbol/strategy/asset/timeframe/source identifiers, non-sequence bar containers and non-object candle rows before attribute access or string coercion. Numeric setting and OHLCV conversions also translate integer-to-float overflow and other unrepresentable values into explicit validation errors rather than leaking OverflowError.

Regression coverage in tests/test_trading_intelligence_backtest.py includes malformed payloads/candles, non-text identifiers, huge integer sizing settings and huge integer volume. This is defensive library-boundary validation only; it does not authenticate symbols, validate venue metadata or establish market-data provenance.


## Dec 18 — reject future-dated backtest bars

The direct OHLC backtest entry point now rejects a dataset whose latest timezone-aware candle timestamp is later than the server UTC clock. This prevents future-dated rows from being silently treated as historical observations. The rule is enforced in the deterministic engine (not only at the HTTP boundary) and has a direct-library regression test. It does not authenticate timestamps, prove exchange publication time, correct clock skew, or establish point-in-time universe/corporate-action integrity.


## Dec 19 — walk-forward direct-call validation

- Hardened the walk-forward research engine for direct Python callers: payload must be a mapping, bars must be a non-string candle sequence, and initial capital rejects booleans, non-representable values, non-finite values and values above the engine's INR 1e12 safety bound.
- Added direct-call regressions for malformed payload/container types and invalid capital values. API schema validation remains in place; this closes the separate domain-call boundary rather than relying on FastAPI coercion.
- The existing walk-forward implementation still evaluates fixed technical rules on caller-provided OHLCV and labels output as research. It does not authenticate data provenance, correct survivorship/corporate-action bias, validate all venue costs, tune parameters or certify future performance.
- Commit sequence: implementation `3f48b471eb30a3b3d98bf75b24fe7e376cb7f7d6`; regression tests `de0f6e3af91f728aec3c7e35f7cbc0b13a245fa8`. Exact-head CI is required before marking this tranche verified; no local test execution is claimed.


## Dec 19 — walk-forward test collection overflow fix

The full Python regression run on parent `40fba1f401fb30f3fe3dfdc69ee5a4446eab4ff7` failed during pytest collection, before test execution: pytest attempted to stringify the `10**10000` invalid-capital fixture to generate a parameter ID and hit Python's 4,300-digit integer-string conversion limit. The production validation path was not reached. The regression now assigns explicit short IDs with `pytest.param(..., id=...)`, preserving the same huge-integer input and assertion. This changes only test collection metadata, not the walk-forward validation behavior. Exact-head CI for the correction is required before verification is claimed.


## Dec 19 — opt-in confidence-floor abstention for strategy suitability

- The shared suitability gate accepts an optional caller-provided confidence score and minimum score floor. A positive floor requires a score; missing or below-floor scores produce explicit `NO_TRADE` reasons. The default floor is zero, preserving existing callers.
- Scores are bounded to [0, 1], reject booleans/non-finite values, and are explicitly described as uncalibrated caller scores—not probabilities, forecasts or evidence of alpha. Historical calibration diagnostics remain separate; this gate does not fit or apply a calibration mapping.
- Added domain and API regression coverage for missing, below-threshold, inclusive-threshold, out-of-range and boolean values. The compare endpoint inherits the same gate because it evaluates the same request model.
- This remains a research/paper suitability screen, not order authorization. Risk limits and the paper ledger remain separate authoritative controls; atomic strategy-to-ledger BUY reservation is still outstanding.

## Dec 19 — confidence-floor parity in candidate comparison

The `/suitability/compare` endpoint now forwards each candidate's optional `confidence_score` and `minimum_confidence` to the same fail-closed domain gate used by `/suitability/evaluate`. A positive confidence floor therefore cannot be bypassed by switching from single-candidate evaluation to comparison: missing scores and below-floor scores are listed as `NO_TRADE` abstentions, while only candidates meeting the floor remain rankable. If every candidate fails, the comparison recommendation is `NO_TRADE`.

The score remains caller-supplied and explicitly uncalibrated; it is not a probability, forecast or alpha estimate. Confidence gating is opt-in (the default floor is zero), and `TRADE_CANDIDATE`/`RESEARCH_CANDIDATE` remain research/paper statuses, never order authorization. Regression tests cover mixed and all-abstain candidate sets.


## Dec 19 — single-clock suitability evidence consistency

- **Implementation:** `/suitability/evaluate` now captures one server UTC instant and uses it for both the market-observation gate and the event-context freshness diagnostic.
- **Why:** previously the gate and the response diagnostic each called the clock separately. At a freshness boundary, the decision and the displayed age/freshness could disagree by the time elapsed between those calls.
- **Regression:** a deterministic advancing-clock test asserts exactly one clock read and identical market/event evidence ages at the inclusive boundary.
- **Safety:** timestamps remain caller-supplied and unauthenticated; the change makes the response internally consistent but does not verify a feed, authorize an order, or change paper/live execution policy.
- **Verification:** committed; exact-head GitHub Actions must pass before this tranche is marked verified. No local test run or Windows runtime check is claimed.


## Dec 19 — explicit event-context abstention diagnostics

The strategy-suitability API now distinguishes why required event context failed: EVENT_CONTEXT_UNAVAILABLE, EVENT_CONTEXT_TIMESTAMP_MISSING, EVENT_CONTEXT_TIMESTAMP_IN_FUTURE, and EVENT_CONTEXT_STALE. The event_context_evidence.fresh flag is false whenever the caller says the context is unavailable, even if a timestamp happens to be recent. This keeps the explanation aligned with the fail-closed recommendation.

These are diagnostics over caller-supplied metadata only. They do not establish news coverage, source identity, point-in-time authenticity, or event sentiment. A missing/unconfigured news provider remains an explicit abstention, not a neutral or fabricated event signal. Suitability remains research/paper-only.


## Dec 19 — atomic paper BUY event-context freshness recheck

- Suitability-gated paper BUYs now carry an event-context observation timestamp and a bounded maximum age into the ledger transaction.
- The SQLite BEGIN IMMEDIATE path recomputes event-context freshness using its own UTC evaluation instant; a caller-provided event_context_available=true flag cannot by itself satisfy a required event gate.
- Missing, stale, naive, future-beyond-tolerance or invalid-age event evidence fails closed before ledger mutation. The persisted order decision records the caller timestamp, calculated age and source_authenticated=false.
- Regression covers a stale event context rejected with no order/position mutation and a fresh caller-supplied event context accepted as a paper candidate.
- This improves atomic consistency, not source authenticity: caller timestamps and event facts remain unauthenticated. No live order path is involved.


## Walk-forward fold dispersion (Dec 20)

The walk-forward summary reports population standard deviation, range and median absolute deviation (MAD) of the per-fold net-return percentages. MAD is the median absolute distance from the median fold return and is less sensitive than standard deviation to a single unusually large fold. These are descriptive dispersion summaries over the configured small number of consecutive folds; they are not annualized volatility, a Sharpe ratio, confidence intervals, a probability of loss, or evidence of future performance. Interpret them alongside fold count, dates, trades, costs and the worst-fold return. The implementation uses no external statistics dependency.


### Even-fold robust dispersion regression (Dec 20)

The walk-forward summary computes the fold-return median once and uses that same center for median absolute deviation (MAD). Regression coverage now includes both three-fold (odd sample) and four-fold (even sample) evaluation, recomputing the expected median and MAD from returned fold values. This specifically exercises the conventional midpoint median for an even number of folds. These remain descriptive diagnostics over a small fold sample, not calibrated uncertainty or a forecast. Code commit: `6aaf780fc129a25010c8ff3485fd730a49970e6b`; regression commit: `87af2d5d6a9b8d8ff93588a73ea4c6e13b83318b`. Exact-head CI for the latest branch head is pending.


## Walk-forward downside fold-return RMS (Dec 20)

The walk-forward summary also reports `fold_downside_rms_percent`: the root mean square of negative per-fold net-return percentages, with positive folds contributing zero. This is a descriptive downside-only dispersion measure over the configured 2–5 folds, not annualized downside deviation, expected shortfall, probability of loss, a confidence interval or a forecast. Interpret it alongside the worst-fold return, fold count, dates, trades and modeled costs. It is calculated from the already-reported fold returns and adds no dependency or model fit.


## Negative-fold frequency (Dec 20)

The walk-forward summary reports `negative_fold_count` and `negative_fold_rate_percent`, derived directly from the net return of each out-of-sample fold. This makes the frequency of losing periods visible alongside positive-fold rate, median return, dispersion and worst-fold return. A fold is counted as negative only when its reported net return is strictly below zero; a zero-return fold is neither positive nor negative. This small-sample descriptive frequency is not a probability estimate, calibrated confidence or forecast. It depends on the chosen fold partition and supplied history.
