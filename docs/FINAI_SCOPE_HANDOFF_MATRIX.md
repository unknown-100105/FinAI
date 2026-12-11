# FinAI scope-to-implementation handoff matrix

**Updated:** 2026-12-07  
**Branch:** `work/finai-completion-research`  
**Purpose:** prevent broad requirements from being silently treated as complete. This is an implementation-status ledger, not a production-readiness declaration.

Status meanings: **Implemented** = code exists; **Tested** = automated contract/regression tests pass; **Integrated** = exposed through the intended application workflow; **Verified** = independently exercised in the target runtime with real permitted dependencies. CI does not imply real-market or Windows-runtime verification.

## Trading Intelligence

| Capability | Implemented | Tested | Integrated | Verified / limitation |
|---|---|---|---|---|
| Instrument and strategy catalogs | Partial | API tests | Catalog/status UI | Catalog breadth is not equivalent to working execution for every instrument |
| OHLCV signal analysis (trend, momentum, mean reversion, breakout) | Yes | Yes | Scanner/API | Caller-supplied/synthetic candles only; no live feed |
| Existing-risk input to standalone allocator | Yes (mandatory finite non-negative `open_risk_amount`; omitted risk fails closed) | Focused regression tests added | Risk-budget API/domain function | Explicit zero is allowed only when caller establishes no open risk; ledger-derived risk and atomic order coupling remain outstanding |
| Risk sizing, stale-data/cost abstention, confidence floor, net-edge floor, shared aggregate new-notional cap and optional price tick validation | Partial | Yes (unit/API regressions; tick-alignment cases added) | Risk-budget API | Tick alignment is enforced only when caller supplies `tick_size`; it is not authenticated against venue specifications. Cap applies only to new candidates in one request, not existing holdings; issuer/sector/correlation concentration and broker margin remain outside this allocator |
| Paper risk-preview execution spread gate | Implemented: candidate observed/max spread fields are now accepted by strict API and forwarded to allocator | New API regressions cover over-limit abstention and incomplete gate-pair validation | Paper risk-budget preview endpoint | Caller-supplied spread estimates only; not live quotes, authenticated venue data or a fill guarantee |
| Numeric input type safety and correlation-matrix validity | Implemented | Allocator/API regressions include boolean rejection, positive-semidefinite rejection, singular PSD acceptance, absolute-threshold boundary and normalized duplicate symbols; new correlation cases await exact-head CI | Risk-budget domain function and correlation guard endpoint | Raw JSON booleans are rejected before float coercion; matrix is checked for square/symmetric/bounded/unit-diagonal/PSD invariants. Estimates remain caller-supplied and unauthenticated; no timestamp/provenance or holdings-weighted covariance calculation |
| Optional caller-supplied margin-aware candidate sizing | Implemented | Unit/API regression added | Risk-budget API | Shares `available_margin_amount` across candidates with `initial_margin_per_unit`; no venue contract master, span offsets, maintenance margin, collateral or margin-call engine. Not a broker margin check |
| Optional caller-declared group exposure ceiling | Implemented | Allocator regressions added; exact-head CI pending | Strict risk-budget API | One shared notional ceiling per explicitly named group (e.g. sector/issuer) across the ranked batch; every candidate group must be present in the caller snapshot, including zero balances. Group membership and existing balances are unauthenticated caller inputs; no correlation/beta/delta inference and no atomic broker pre-trade check |
| Pairs OLS, Engle–Granger, AR(1) half-life, frozen holdout diagnostics | Yes | Yes | Pairs Research Lab | Research-only; real-market calibration/power not established |
| Pair-universe BH/BY FDR discovery | Yes | Yes | API + UI | Family must be predeclared; FDR does not cure post-hoc mining/survivorship |
| Pair reproducibility manifests | Yes | Yes | UI | Submitted-input hashes only; provenance is USER_SUPPLIED_UNVERIFIED |
| Statistical-arbitrage suitability gate | Implemented | New regression tests | Strategy suitability ranker | Candidate remains NO_TRADE unless pair diagnostics, calibration/holdout separation and survivorship review are explicitly attested; flags are caller assertions, not independent proof. |
| Pair HAC midpoint structural-break gate | Yes | Yes | Analysis/backtest gate | Fixed midpoint test, not arbitrary break discovery; non-rejection is not proof of stability |
| Reproducible paired backtest | Partial | Focused tests | Pairs UI/API | Costs/gates are not a complete exchange microstructure simulator |
| Options strategy suitability registry (covered calls, protective puts, collars, straddles/strangles, iron condors, butterflies, calendars/diagonals, vertical spreads) | Implemented as explicit strategy identifiers and qualitative regime-fit priors | New parametrized domain tests added; exact-head CI pending | Strategy suitability ranker | Every named structure requires options asset context, caller-declared valid leg metadata and verified contract metadata; ranking is not a payoff/Greeks/margin/expiry/assignment/settlement calculation. Existing option analytics remain separate. |
| Cross-exchange, basis, calendar and funding arbitrage | Partial: suitability gates cover cross-venue, basis, calendar and funding styles; funding accepts crypto and metadata-verified futures | Domain regressions cover asset eligibility and fail-closed missing quote evidence | Strategy suitability API; research/scanner path | No live synchronized feeds, authenticated venue/contract master, complete funding/borrow/carry schedules, margin/collateral, latency-aware execution legs or verified real-time arbitrage |
| Portfolio-level allocation, correlated exposure, stress budgets | Partial | Existing portfolio tests | Portfolio workspace | Research stress DAGs are not calibrated causal risk |
| Paper trading | Implemented simulator; BUYs atomically gated by ledger-derived stop-risk budget when enabled | Yes (ledger/API regressions) | UI/API | Simulated prices/orders only; long-only stops, caller-supplied multiplier, no brokerage execution |
| Persisted issuer concentration in paper risk preview | Implemented for one candidate per issuer per preview; candidate cap is tightened by ledger-derived remaining issuer allowance | New API regressions added; exact-head CI pending | Paper risk preview API | User-supplied issuer labels are unauthenticated; duplicate issuer candidates are rejected rather than jointly ranked; preview does not reserve capacity for later orders |
| Alerts, journal and attribution | Partial / existing foundations; realized attribution now includes gross and net profit factors | Focused attribution regressions; exact-head CI pending for latest net-factor change | Attribution primitive/API | Descriptive closed-trade inputs only; not causal attribution or proof of skill. End-to-end strategy-to-alert-to-journal workflow remains outstanding |
| Live broker execution | Intentionally disabled | Safety contracts only | Not exposed | Requires separate explicit authorization, provider credentials, environment checks and kill-switch work |

### Dec 8 — multi-timeframe confirmation: API scanner vs suitability primitive

- The **market scanner API** accepts both base and higher-timeframe OHLCV arrays. It independently calls the deterministic market analyzer on each supplied candle set, requires the confirmation timeframe to be strictly higher, and only preserves a directional base recommendation when the higher-timeframe recommendation agrees. A higher timeframe cannot promote a base-timeframe `NO_TRADE`; conflict or higher-timeframe abstention blocks the candidate. This is a real candle-derived confirmation path for caller-supplied data, not a live feed.
- Separately, the **strategy suitability ranker** supports the opt-in policy flag `require_multi_timeframe_confirmation`. When enabled, trend-following, momentum, breakout and futures-directional candidates require `multi_timeframe_confirmed: true`; that primitive accepts an upstream assertion and does not itself calculate candle indicators. Keep these two contracts distinct.
- Scanner timestamp alignment/cadence, point-in-time provenance and trusted feed freshness are still not established merely by supplying two candle arrays. Synthetic fixtures are research/demo evidence only.
- Exact-head CI for the current branch head `41d7e03038e082cd2c702bd31555be88db186356`: push Core Validation, Full Python Regression and Knowledge Substrate passed; PR Core Validation, Research Schema, Concept Bottleneck, Knowledge Substrate and Full Python Regression passed. Windows launcher parse, frontend build, backend keyless and RAG keyless jobs passed in Core Validation. These results verify that exact SHA in CI, not real feeds or Windows runtime.

## AI/model and technology scope

The authoritative 32-category catalog and selected/deferred rationale are in [AI_MODEL_TECHNOLOGY_MATRIX.md](AI_MODEL_TECHNOLOGY_MATRIX.md). The reference categories are: Language & Reasoning; Transformer architectures; Classical ML; Deep Learning; Sequential & Time-Series; Statistical Forecasting; Graph & Network; Causal AI; Bayesian & Probabilistic; Reinforcement Learning; Multi-Agent; Anomaly & Fraud; Clustering & Unsupervised; Dimensionality Reduction & Representation; Generative AI; Computer Vision; Speech & Audio; Multimodal; Embedding & Retrieval; Memory & Knowledge; Optimization & Search; Robotics & Control; Symbolic & Logic; Decision Intelligence; Game Theory; Digital Twin & Simulation; Financial & Quantitative; Biological-Inspired; Self-Learning & Adaptive; AI Architecture & Intelligence Frameworks; Non-model Intelligence Engines; Meta-intelligence.

Selection rule: this is a reference catalog, not a mandate to load or implement all categories. Use deterministic arithmetic, accounting, risk and policy for high-stakes calculations. Python/FastAPI is the current research/API boundary; React/TypeScript is the UI; SQLite is the zero-service local ledger; FTS5 plus optional FAISS is retrieval. Rust is deferred until a measured performance or safety boundary justifies its build/FFI/Windows packaging costs. No measured model accuracy, resource footprint or latency may be claimed without a reproducible benchmark.

### Required model-selection behavior

- **Recommended / Best for Me** should be the default policy target for Windows 11, i5-12450HX, 16 GB RAM and RTX 4060 Laptop 8 GB VRAM.
- Cloud-first inference means users must not download large weights or install local inference runtimes. Provider secrets and weights remain server-side.
- The currently useful keyless baseline is deterministic engines, Python CPU research, local SQLite and lexical retrieval. The task selector now explicitly registers risk sizing, technical screening, volatility estimation, portfolio optimization, systemic risk, multilingual explanation, fraud/anomaly research, strategy suitability, options risk analysis, arbitrage screening, chronological backtest validation and event context. New trading tasks select deterministic engines or explicitly report missing event sources; this is routing metadata, not proof that every downstream workflow is complete. A complete task-aware hosted specialist router, multi-provider health/failover/circuit breaker/quota/monitoring, live resource telemetry and override UI are **not yet verified end-to-end**.
- Fast, High-accuracy/Research and Offline-only profiles must not be presented as selectable working modes until their behavior is wired and tested.
- Hosted inference is not inherently free. No paid account, paid resource, or billing is authorized. A ₹0 path must continue to function without hosted AI or live market data; optional paid services must be labeled with current cost/limit terms.
- Model alternatives (ARIMA/SARIMA, GARCH, regression, Bayesian, tree ensembles, SVM, clustering, anomaly detection, CNN/RNN/LSTM/GRU/Transformers, GNN/SCM, Monte Carlo, optimization, RL research, NLP/sentiment, calibration and hybrid methods) are selected only after task-specific leakage-safe evaluation against simple baselines. RL remains research/simulation only.

## Preserved unresolved terminology and scope

- **“stair” / “STAI”:** preserve both literal forms until the user confirms the intended expansion. Repository research includes a STAIR table-of-contents retrieval/schema candidate. This does not establish that “stair” in the broader feature request meant that paper/model. Paper-faithful STAIR training/retrieval remains outstanding; the isolated lexical/context baseline is not the paper's model.
- **“EPO”:** unresolved acronym. Do not treat it as a proprietary instrument. For planning only, it may refer to equity, IPO and/or options coverage; keep those as separately named, explicit asset/workflow categories until authoritative clarification exists.
- Multilingual finance: routing and selected Tamil/Hindi lexicon research exist, but broad Tamil/Telugu/Kannada/Malayalam/English financial accuracy and hosted generation are not verified.
- Causal/systemic risk: DAG stress propagation and cyclic sensitivity candidates are assumption-driven research prototypes, not causal discovery, calibrated systemic-risk prediction or production SCM.
- NCM means Next-Concept Modeling in the research notes; the paper's model/checkpoints are not a validated finance predictor and remain deferred.

## Other application scope

| Area | Current position | Outstanding verification |
|---|---|---|
| Keyless deterministic calculators | Implemented/tested | Independent financial reference validation |
| Hybrid RAG (FTS5/FAISS/RRF/provenance/freshness) | Implemented/tested in CI | Large-corpus recall, source authenticity and Windows runtime |
| SQLite paper ledger and guarded import/export | Implemented/tested | Multi-user hosted concurrency/tenant isolation |
| Security/privacy and authority | Partial | Production identity/RBAC, tenant isolation, threat-model and deployment review |
| Deployment/monitoring | Partial | Hosted operations, observability, backups and recovery drills |
| Windows clone-and-run | Launcher/build parse tested in CI | Actual clean Windows 11 runtime smoke test |
| Real market feeds/provider keys/broker APIs | Not configured | External credentials, terms, quotas and live validation |

## Release gates before handoff

1. Keep `main` untouched; keep PR #27 draft/open/unmerged.
2. Record exact branch head and exact-head CI links for each implementation tranche.
3. Run full Python regression, core backend/RAG/frontend/launcher validation, and research workflows after code changes.
4. Distinguish fixture/synthetic research evidence from real-market evidence.
5. Verify no live brokerage path can be activated by default; never place live orders during this work.
6. Publish a final feature-by-feature matrix with implemented/tested/integrated/verified states, exact SHA, CI, known blockers and Windows PowerShell setup instructions.
7. Do not claim production readiness while live feeds, hosted inference capacity, external provider keys, broker safeguards and Windows runtime remain unverified.


## Addendum — options engine verification correction (2026-12-03)

The options row above is a historical snapshot and is superseded by the implementation now present in `trading_intelligence/options.py`, `app/trading_intelligence_api.py`, and `tests/test_trading_intelligence_options.py`:

| Capability | Implemented | Tested | Integrated | Verified / limitation |
|---|---|---|---|---|
| European BSM valuation and local Greeks | Yes | Reference values, put-call parity, sign and expiry tests | Options analysis API | Formula-level tests only; no independent market-data validation |
| Multi-leg payoff and strategy classification | Yes | Calls/puts, verticals, straddles/strangles, iron condor, butterflies, covered calls, protective puts, collars, calendars and diagonals | Options API and strategy catalog | Generic custom legs are accepted; classification is not proof of margin eligibility |
| Per-leg expiry and nearest-expiry mark-to-model | Yes | Calendar/diagonal and expiry-boundary tests | Options API | Constant per-leg IV at the horizon; no volatility-surface dynamics or path simulation |
| Fees, multipliers and payoff curve | Yes | Linear multiplier/fee and monotonicity invariants added in this tranche | Options API | User-supplied multiplier/fees; no exchange lot, tax, margin, assignment or settlement verification |
| Live option chain / broker margin | No | Not applicable | Not connected | Provider and contract metadata are absent; must remain clearly unavailable |

The options engine is therefore **implemented and API-integrated for European model scenarios**, not production options execution. The new tests check payoff monotonicity for long calls/puts, linear scaling by contract multiplier, fee subtraction, and the absence of global-risk claims for a naked short call. CI must pass on the exact resulting head before these new assertions are marked tested. No live feed or brokerage path was enabled.


## Dec 3, 2026 — direct Black–Scholes boundary validation

- Hardened the exported `black_scholes` function itself, not only the FastAPI/Pydantic request model. Direct research-script and Python callers now receive deterministic `ValueError` failures for non-finite inputs, non-positive spot/strike, unsupported option types (including at expiry), out-of-range maturity/rates/dividend yields, and zero/over-limit volatility.
- Bounds mirror the public options API: maturity 0–10 years, rates/dividend yield −20% to +50%, and volatility greater than 0 through 500%. This prevents invalid direct calls from returning plausible-looking values or reaching division-by-zero/log-domain failures.
- Added parametrized direct-function regressions for invalid spot, strike, maturity, zero volatility, NaN volatility, invalid option type, and an explicit expiry/unknown-type case.
- Files: `trading_intelligence/options.py`, `tests/test_trading_intelligence_options.py`.
- Exact code/test commits: `8d20b9d50c3f179702cef3e6ed17af866352e9fa` and `0bfc65321e964f27988667ecc89182aba3ab85de`.
- Status: implemented and committed; exact-head GitHub Actions results must be checked before marking CI-tested. No market feed, broker margin, exercise/assignment, taxes, settlement or live execution is implied.


## Dec 3, 2026 — shared portfolio risk-budget tranche

- Added `trading_intelligence/risk_budget.py`: deterministic stop-distance sizing across a ranked candidate set against one shared portfolio stop-risk budget. Existing open risk is deducted before allocation; candidate net edge is reduced by caller-estimated costs; per-position notional caps apply.
- Added fail-closed `NO_TRADE` decisions for active kill switch, drawdown at/above limit, non-positive net edge, and exhausted risk budget. Inputs reject non-finite values, invalid stop/entry, out-of-range confidence and unbounded candidate counts.
- Exposed through `POST /api/v1/trading-intelligence/portfolio/risk-budget` with strict Pydantic request models (`extra=forbid`). Response explicitly says `live_execution=false`.
- Added unit coverage for shared-budget cap, deterministic ranking, costs-over-edge, kill switch, drawdown halt, open-risk deduction, invalid inputs, endpoint contract and extra-field rejection.
- Boundary: stop-distance risk is an approximation; gap risk can exceed it. Correlation, sector/issuer concentration, borrow, exchange margin, contract multipliers, taxes, venue rules and portfolio covariance are not inferred. This is not yet wired to the paper-order commit path and must not be treated as a broker allocation engine.
- Status: code and tests committed; exact-head CI lookup is the verification gate. No market provider or broker credential is required; no live orders are possible through this endpoint.


## Dec 3, 2026 — paper-ledger risk-budget preview integration

- Added `POST /api/v1/paper-trading/risk-budget/preview`. It reads current equity and drawdown/paused state from the persistent local paper ledger and feeds those controls into the shared deterministic risk allocator.
- Added strict request schemas and regression tests for ledger equity integration, paused-simulator abstention, and unexpected-field rejection. Core CI now explicitly runs both the allocator unit tests and paper-ledger preview integration tests.
- The preview reports `preview_only=true`, `orders_created=0`, and `live_execution=false`. It does not persist stop levels or existing stop-risk; the caller must provide `open_risk_amount`.
- **Integration boundary:** paper order placement does not yet atomically enforce the preview result. This is not a guarantee against concurrent orders or stale marks. A follow-on should persist per-position stops/risk and enforce sizing inside the same SQLite transaction that commits a paper BUY.
- Status: implemented and CI-wired; exact-head workflow results pending at the time of this note. No live orders, market providers or paid services.


## Dec 3, 2026 — duplicate-symbol risk-budget guard

- Hardened `allocate_portfolio_risk` to reject duplicate candidate symbols after trim/uppercase normalization. Without this guard, a caller could submit the same instrument more than once and consume the shared stop-risk budget through multiple independently ranked rows, obscuring single-instrument exposure.
- Added a case-insensitive duplicate-symbol regression (`abc` versus ` ABC `) to `tests/test_trading_risk_budget.py`.
- This is input-integrity protection, not correlation, issuer, sector, currency or cross-venue concentration control. Distinct symbols may still be highly correlated; that risk remains outside this allocator.
- Exact implementation/test commits: `e99206c` and `4b5965f`. Exact-head CI is the verification gate; no local test execution is claimed.


## Dec 3, 2026 — risk-preview boundary and CI test isolation

- Corrected the allocator's drawdown semantics: `max_drawdown_percent=0` disables this optional guard, while a positive threshold remains fail-closed at or above the threshold. The paper ledger uses zero to represent an unconfigured/disabled drawdown threshold; treating it as breached caused every otherwise valid preview to abstain.
- Added a regression proving a zero threshold permits sizing when all other gates pass. Existing positive-threshold and kill-switch tests continue to require abstention.
- The exact prior head `1003a1e256d45215fc7415aea656cc3f7870fa43` exposed shared TestClient loopback rate-limit coupling in the large API suites: unrelated POSTs share one synthetic peer IP and can consume the process-local default 120/minute bucket. Core and full-suite CI jobs now set `FINAI_RATE_LIMIT_PER_MINUTE=0` for those broad tests; `tests/test_rate_limit.py` independently exercises enforcement using an isolated middleware configured with a small limit.
- Prior-head failures: Core 3 failed / 547 passed; Full Regression 3 failed / 768 passed. RAG, frontend build, Windows launcher parsing, Research Schema, Concept Bottleneck and Knowledge Substrate passed. Exact-head reruns on `c580e033c25a79c9084b0c03d672595b50039e13` were queued/in progress at documentation time; do not mark the new fixes CI-verified until these reruns complete.
- No production rate-limit behavior was disabled in the app itself; only CI test-job environment was changed. No live trades, paid services or main-branch writes.



## Dec 3, 2026 — side-aware and multiplier-aware risk sizing

- The shared risk-budget allocator now accepts LONG/SHORT direction. LONG candidates must place stops below entry; SHORT candidates must place stops above entry. Wrong-side stops fail closed instead of being treated as a positive absolute distance.
- Added an explicit caller-supplied contract multiplier (default 1 for backward compatibility). Both stop-risk per unit and notional now include the multiplier, preventing a futures/options-like contract from being sized as if one quoted price unit equalled one currency unit.
- The strict API request schema exposes side and multiplier; unknown fields remain rejected.
- Added regressions for short sizing, wrong-side stops, multiplier scaling and invalid multipliers.
- Limitation: multiplier is not looked up or verified against exchange contract specifications. Quantity lot steps, tick sizes, option premium/Greeks, margin, FX conversion, fees/taxes, borrow and gap risk remain external inputs or outstanding work. This still does not atomically enforce risk at paper-order commit.
- Status: implementation and regression cases committed; exact-head CI must pass before marking tested/verified.


## Dec 3, 2026 — explicit open-risk input for paper sizing preview

- Changed `PaperRiskBudgetPreviewRequest.open_risk_amount` from an implicit zero default to a required finite non-negative input. The paper ledger does not persist per-position stop prices, so it cannot truthfully derive open stop-risk. Silently assuming zero could overstate available portfolio risk capacity whenever positions are open.
- Updated the paused-simulator fixture to pass an explicit zero and added a regression asserting that omission is rejected with HTTP 422.
- This is a fail-safe API contract, not atomic order enforcement: callers still calculate and submit open stop-risk, and the ledger still does not persist stops or enforce this preview during BUY commit. A complete transaction-level risk engine remains outstanding.
- Code commit: `b031d83a54eacf389d3fcb5ba13137eded97a12c`; regression commit: `e168e97ab8ed861da97453e858c983d25a1d6cab`. Exact-head CI is pending; do not mark tested/verified until it passes.


## Dec 3, 2026 — instrument quantity-step-aware risk sizing

- Extended the deterministic shared portfolio risk allocator with a caller-supplied positive `quantity_step` (default 1, preserving whole-unit behavior). Candidate units are rounded **down** to the nearest allowed increment after both shared stop-risk and notional caps are applied; sizing never rounds upward through a risk boundary.
- If the resulting quantity is below one permitted increment, the candidate returns `NO_TRADE / NO_AFFORDABLE_POSITION` rather than a fractional lot.
- Exposed `quantity_step` in the strict risk-budget API candidate schema and returned the applied step in each allocation for explainability.
- Added regressions for fractional increments, risk-bound preservation, invalid/non-finite steps and the unaffordable-minimum-step case.
- Contract multiplier and quantity step remain caller-supplied, not validated against a live exchange/instrument master. Tick size, minimum notional, lot catalogue, margin, borrow, FX conversion, fees/taxes, correlation and atomic paper-order enforcement remain outstanding. Default step 1 is conservative for whole-unit instruments; fractional instruments must explicitly supply their valid increment.
- Implementation/test commits: `21815c1620043071428c6d0784ed21079d90cb5e`, `3a767638faba0402fab3db6e1c70ca386e4b5feb`, `5bc54758aa90df5af9c1ddf08a8312a9f3b2c7ba`. Exact-head CI is pending; do not mark tested/verified until Actions completes.


- Follow-up hardening: quantity-step rounding uses strict mathematical floor with no positive epsilon, so floating-point tolerance cannot round a candidate upward across a risk/notional boundary. Exact commit: `c16d30445607d8f97a683c7bf8a3f7aaa2b0f358`.


## Dec 3, 2026 — quantity-step test expectation correction

- Exact-head Actions for `6cdc44c1a9fc8d29c7a7736b48b7583783a1809d` exposed one incorrect test expectation, not an allocator defect: with equity ₹1,000, 1% risk (₹10), entry ₹10, stop ₹9 and quantity step 0.3, the correct strict-floor result is 9.9 units (33 increments), not 0.9. The prior test incorrectly expected only three increments.
- Full regression reported 563 passed / 1 failed; Core Validation backend-keyless failed on the same assertion while frontend build, Windows launcher parsing, RAG, Knowledge Substrate, Research Schema and Concept Bottleneck passed.
- Corrected the assertion to 9.9 in commit `dbcbc6a7afa4581bd8b5c616c7142446e9384a06`. This correction has been committed; new exact-head CI must pass before marking quantity-step behavior verified.
- No allocator logic was loosened. The quantity remains rounded down, and risk remains at or below the ₹10 cap. No main-branch changes or live execution.



## Dec 3, 2026 — risk allocator market-data abstention gate

- Added a per-candidate `data_status` field to the deterministic portfolio risk allocator and strict API request schema. Values are `VALID`, `STALE`, `MISSING`, or `UNAVAILABLE`; any value other than `VALID` returns `NO_TRADE / MARKET_DATA_STALE_OR_MISSING` with zero units and zero allocated stop-risk.
- The response echoes the data status so a caller can audit why a candidate was accepted or rejected.
- Added regression cases for stale, missing and unavailable data, plus the valid-data path.
- Important trust boundary: the default `VALID` preserves existing callers and is only a caller assertion. The allocator does not independently verify timestamps, feed provenance, quote freshness, bid/ask spread or market session. Production integration must derive this status from a trusted market-data adapter and should not allow a UI/user to self-certify live data.
- Exact commits: `ec671f04cef8baa13da20e210cda612013dd32bf` (engine), `5a13ce95e0b8c3e6be7c45c3142a0bce1d350beb` (tests), `718e713b6fcbdb10092ba0992d593b74a52ce044` (API).
- Status: implemented and API-integrated; exact-head CI is pending. No live data source or broker execution is implied.


## Dec 3, 2026 — timestamp-derived candidate freshness gate

- Risk-budget candidates now optionally carry a timezone-aware ISO-8601 `observed_at` timestamp and bounded `max_data_age_seconds` (default 300 seconds, maximum 24 hours). When present, the allocator derives freshness itself rather than trusting a caller's `data_status=VALID`: expired observations become STALE and timestamps more than 30 seconds in the future abstain with `MARKET_DATA_FRESHNESS_UNVERIFIED`.
- Exposed both fields through the strict Pydantic candidate schema and echoed them in allocation results. Added regressions for stale timestamp overriding VALID, future timestamps, naive/malformed timestamps and excessive age windows.
- Backward-compatibility boundary remains explicit: when `observed_at` is omitted, `VALID` is still only a caller assertion. This does not authenticate provider identity, signature, exchange sequence, clock synchronization, market session or quote provenance. Production adapters must attach trusted server-observed timestamps and provenance; untrusted browser clients must not be allowed to certify freshness.
- Exact-head CI is required before marking this tranche tested/verified. No live feeds or brokerage execution were enabled.


## Dec 3, 2026 — timestamp freshness exact-head verification gate

Implementation commit: `9a88d94d5496b8eebc514a4c03453b4c316fcad8`. The Git-data ref update did not return any Actions runs for push or pull_request, and combined commit status was empty. This is not evidence of a pass or failure; CI was not observed to start for that commit. A documentation-only contents update follows to ensure a standard branch push event is generated. Re-check the resulting exact head and all required workflows before marking this feature tested/verified.


## Dec 3, 2026 — timestamp validation regression correction

- Exact-head CI for `0b19d57af454d558a46becdd27fac9894aa1cdea` found one assertion-message mismatch in the naive-timestamp branch: implementation correctly rejected a timezone-naive value, but used wording different from the shared timezone-aware ISO-8601 validation contract.
- Unified the exception text to `observed_at must be a timezone-aware ISO-8601 timestamp` without changing acceptance/rejection behavior.
- Prior exact-head CI: Core Validation backend-keyless failed with 1 assertion mismatch; Full Python Regression reported 793 passed / 1 failed. Frontend build, Windows launcher parsing, RAG, Knowledge Substrate, Research Schema and Concept Bottleneck passed. This is a code/test contract correction, not a broad-suite pass.
- Fix commit: `0055905c9c1e9179d63398f8fd8e8aa8399df31e`. Exact-head CI for this fix must complete before the timestamp gate is marked verified.


## Dec 3, 2026 — trusted timestamp required at risk-sizing API boundary

- Exact-head CI on the timestamp-freshness tranche exposed one assertion-message mismatch: the naive timestamp was correctly rejected, but the error text differed from the common timezone-aware ISO-8601 contract. Unified the message in `trading_intelligence/risk_budget.py` (fix commit `0055905c9c1e9179d63398f8fd8e8aa8399df31e`). The preceding runs reported 572 passed / 1 failed in backend-keyless and 793 passed / 1 failed in full regression; the sole failure was that message mismatch.
- Tightened the public `POST /api/v1/trading-intelligence/portfolio/risk-budget` schema: `observed_at` is now required and length-bounded. An API caller can no longer omit the observation timestamp and rely on the backward-compatible core-function default `VALID` assertion. The allocator independently evaluates its age when supplied.
- Added an API-schema regression for missing `observed_at` and changed the endpoint success fixture to a current UTC timestamp so it remains fresh during CI.
- Direct Python callers of `allocate_portfolio_risk` retain the legacy optional timestamp path for research compatibility; the public API is stricter. Timestamp presence/age still does not authenticate feed source, signature, sequence number, exchange clock or provenance. Server-side market-data adapters must supply trusted timestamps; do not expose this API directly to untrusted clients without authentication/authorization.
- Code commits: `0055905c9c1e9179d63398f8fd8e8aa8399df31e`, `3a28054580a6e49e8cff09dc187e07219e06127a`; test commits: `65089d7bdecae774c575c2320f915c7d215f48c6`, `210089cecc822c2a3cef6c865982d30653bb0d72`. Exact-head CI remains the verification gate.


## Dec 3, 2026 — require explicit open-risk input at public sizing API

- Follow-up inspection found that the public `PortfolioRiskBudgetRequest` still declared `open_risk_amount=0` by default, despite the earlier handoff note describing it as required. This was a real contract/documentation mismatch: callers could omit existing portfolio stop-risk and silently receive a full fresh budget.
- Changed `open_risk_amount` to a required finite, non-negative API field. Explicit zero remains valid when the caller has established that there is no existing stop-risk; omission now fails Pydantic validation.
- Updated the endpoint success fixture to pass explicit zero and added a regression asserting omission is rejected. This does not solve the ledger integration gap: the preview still cannot derive existing stop-risk from persisted position stops, because per-position stops are not yet stored. Callers must not invent zero when positions have untracked risk.
- Commits: `95d31d7fd1bdf5c4d7163869c6357dae11f37142` (API), `73b72d674f61be4d508b4e5dcea59dc3b2debe56` (test). Exact-head CI must pass before marking verified.


## Dec 3, 2026 — explicit open-risk API contract exact-head verification

- Exact branch head before this verification note: `f5ff3c3901b6b8babbd0b12c84a1ce1522029b06`.
- Corrected a previously undocumented schema mismatch: `PortfolioRiskBudgetRequest.open_risk_amount` is required (finite, non-negative); omitted input now fails validation, while explicit zero remains accepted. Added a regression for omission. This prevents a caller from silently receiving the full risk budget by omitting already-open stop-risk.
- Exact-head GitHub Actions for `f5ff3c3901b6b8babbd0b12c84a1ce1522029b06` completed successfully: push Core Validation #1167, Full Python Regression #1007, Knowledge Substrate #838; pull_request Core Validation #1168, Full Python Regression #1008, Knowledge Substrate #839, Research Schema #727, Concept Bottleneck #418. All listed runs concluded success.
- This verifies CI execution for the schema and regression changes, not runtime integration with persisted positions. The paper ledger still does not persist stop prices / multipliers and the caller supplies `open_risk_amount`; atomic risk enforcement at paper BUY commit, concurrency protection, trusted feed provenance, exchange instrument-master validation, correlation-aware exposure and Windows runtime testing remain outstanding.
- PR #27 remains draft/open/unmerged; `main` untouched. No live execution, provider credentials or paid infrastructure.


## Dec 3, 2026 — terminology reconciliation: `stair` / STAIR versus `STAI`

- Cross-checked the literal user term `stair` against issue #26's authorized research scope. The repository checklist already defines **STAIR** as a paper-specific, structure-aware retrieval evaluation/prototype, explicitly distinguished from generic hierarchical retrieval. Treat the user's lowercase `stair` as a likely reference to that STAIR research item, while preserving the original spelling in the traceability checklist.
- This is a scope reconciliation, not a claim that the paper-faithful STAIR method is implemented or verified. Paper/source-specific algorithm reconstruction, benchmark/ablation against FTS5/FAISS/hybrid and generic hierarchy, and an explicit Replace/Add/Hybridize/Defer/Reject decision remain outstanding until evidenced.
- **STAI** is a separate literal token and remains unresolved; do not merge it with STAIR or invent an expansion. **EPO** also remains unresolved; equity/IPO/options are only possible interpretations, not an established acronym.
- Issue #26 remains the canonical research scope record. Preserve all three tokens in the final feature-by-feature completion checklist.


## Dec 3, 2026 — exact-head CI reconciliation (802f4b7)

The current branch head is `802f4b7fea9640c395fea46b7976ea9e41487ab3` (commit: `docs: reconcile stair and STAIR research scope`). GitHub Actions was queried by this exact SHA for both push and pull_request events. All returned workflows completed successfully:

- Push: Core Validation #1171, Full Python Regression #1011, Knowledge Substrate #842.
- Pull request: Core Validation #1172, Full Python Regression #1012, Research Schema Checks #729, Concept Bottleneck Research #420, Knowledge Substrate #843.

This confirms CI workflow success on the exact current head, including the preceding risk-budget/schema changes. It does **not** mean the outstanding runtime and market-data integrations below are verified. The current risk allocator still accepts a caller-supplied `VALID` status when `observed_at` is omitted; when present, the timestamp is age-checked but source authenticity, exchange sequence, clock synchronization and provenance are not authenticated. The paper ledger still does not persist per-position stops/multipliers or derive open risk atomically at BUY commit. Correlation-aware exposure and exchange lot/tick/contract-master validation remain outstanding.

PR #27 remains draft/open/unmerged. `main` remains untouched. No live orders, paid infrastructure or external credentials were used.



## Dec 4, 2026 — named options strategy discovery

The strategy registry now exposes individually discoverable entries for covered calls, protective puts, collars, long straddles/strangles, vertical spreads, iron condors and butterflies. Each entry is explicitly `implemented_limited`, names prerequisites and carries a risk disclosure; these are links into the existing European multi-leg payoff/Greeks scenario engine, not exchange-cleared order templates or margin approval.

- Code commit: `6a83b9fd870d256298bad8ab993cc7f1f51cdc6c`
- Regression commit: `ea40cf2b2a0893fec6546f9c280c8de094bff110`
- Added a registry contract test that checks all seven IDs, limited status, non-empty prerequisites and risk disclosures, including assignment and margin boundaries.
- Exact-head push/PR Actions lookup currently returns no runs for `ea40cf2`; this tranche is **not CI-verified yet**. Do not transfer the previous head's green status to this commit.

This improves strategy discovery and makes the boundary visible; it does not add live chains, American exercise, early assignment, exchange margin, lot-size/tick validation, taxes, settlement, liquidity or brokerage execution. Live execution remains disabled.


## Dec 4 implementation — confidence-floor abstention in portfolio risk sizing

- Added optional `minimum_confidence` (0–1, default 0) to `POST /api/v1/trading-intelligence/portfolio/risk-budget`.
- Candidates below the caller-selected score floor now receive `NO_TRADE / CONFIDENCE_BELOW_MINIMUM` with zero units; candidates at the boundary remain eligible if other gates pass.
- The response echoes the configured floor. The contract explicitly says confidence is not calibrated as a probability and is not independently validated; this is a deterministic caller policy gate, not a calibration model.
- Regression tests cover below/equal threshold behavior, invalid/non-finite bounds and API integration. Exact-head CI is pending for this commit sequence; do not mark it verified until the new head's workflows pass.
- Existing fail-closed gates for drawdown/kill switch, market-data freshness and net edge remain unchanged. Correlation-aware exposure, independent confidence calibration, live data provenance and atomic paper-order coupling remain outstanding.


## Dec 4 exact-head verification — option style registry

**Exact branch/PR head:** `13a17ea34a3abc81023990e9145ce888237fc1d2` on `work/finai-completion-research`.

The missing `INCOME`, `VOLATILITY`, and `RANGE_BOUND` style identifiers referenced by multi-leg options strategy metadata were added to the canonical style registry. This repairs the catalogue integrity failure from the immediately preceding commit; it does not assert that every listed style has a validated trading signal or executable strategy.

All five applicable push and pull-request workflow families completed successfully on this exact head:

| Workflow | Push run | PR run | Result |
|---|---:|---:|---|
| Core Validation | [1304](https://github.com/unknown-100105/FinAI/actions/runs/47317263281) | [1305](https://github.com/unknown-100105/FinAI/actions/runs/47317269176) | Passed: backend/keyless tests, hybrid RAG tests, frontend production build, Windows launcher parser |
| Full Python Regression | [1144](https://github.com/unknown-100105/FinAI/actions/runs/47317263315) | [1145](https://github.com/unknown-100105/FinAI/actions/runs/47317269139) | Passed |
| Knowledge Substrate | [975](https://github.com/unknown-100105/FinAI/actions/runs/47317263362) | [976](https://github.com/unknown-100105/FinAI/actions/runs/47317269301) | Passed |
| Research Schema | — | [789](https://github.com/unknown-100105/FinAI/actions/runs/47317269283) | Passed |
| Concept Bottleneck | — | [480](https://github.com/unknown-100105/FinAI/actions/runs/47317269230) | Passed |

This is CI verification of the listed automated contracts only. It is not Windows 11 interactive runtime verification, real-feed validation, exchange contract validation, broker integration, or a production-readiness statement. The core workflow explicitly passed its backend-keyless, RAG-keyless, frontend build and Windows launcher parse jobs. The research workflows passed their schema/provenance/concept test and synthetic benchmark jobs.

The next high-priority trading gap remains the atomic link between persisted paper-order placement and the portfolio risk budget, including ledger-derived existing open risk and concurrent-order protection. Current persisted protective stops are long-only and their multipliers remain metadata supplied by the caller; no live brokerage path is enabled. Trusted market-feed provenance, point-in-time universes, realistic venue costs/margin/settlement, robust holdout/parameter validation, complete attribution, hosted inference capacity and Windows runtime smoke testing remain outstanding. Literal `stair` and `STAI` remain unresolved separately; `EPO` remains unresolved.


## Dec 4 exact-head reconciliation — confidence gate, options registry and paper-risk boundary

- Current branch/PR documentation head: `8936d68c47bf9c2d59f9f2543f4f5f62fee453c4`; implementation head: `13a17ea34a3abc81023990e9145ce888237fc1d2`.
- The risk-budget API's `minimum_confidence` is a caller-defined score floor only. It is not a calibrated probability, model validation, or an independently estimated confidence interval.
- The options style registry includes `INCOME`, `VOLATILITY`, and `RANGE_BOUND` identifiers. Their presence is taxonomy/catalogue integrity, not proof of validated option strategy signals or executable venue support.
- Persisted paper-order BUY admission is coupled to aggregate stop-risk inside the SQLite write transaction when the stop-risk budget is enabled; incomplete stop coverage or a projected breach aborts the simulated order. Stop/multiplier updates are guarded under the same transaction discipline. This is paper-ledger protection, not broker execution.
- The current paper stop lifecycle remains long-only. Multipliers and instrument classifications are caller-supplied, not exchange-authenticated; risk does not fully model gaps, exit fees, taxes, FX, slippage, liquidity, margin, assignment or stop execution failure.

### Exact-head CI evidence

The documentation head `8936d68c47bf9c2d59f9f2543f4f5f62fee453c4` completed successfully on both push and pull-request events:

| Workflow family | Push run | PR run | Result |
|---|---:|---:|---|
| Core Validation | [47334152293](https://github.com/unknown-100105/FinAI/actions/runs/47334152293) | [47334160457](https://github.com/unknown-100105/FinAI/actions/runs/47334160457) | Passed |
| Full Python Regression | [47334152245](https://github.com/unknown-100105/FinAI/actions/runs/47334152245) | [47334160537](https://github.com/unknown-100105/FinAI/actions/runs/47334160537) | Passed |
| Knowledge Substrate | [47334152259](https://github.com/unknown-100105/FinAI/actions/runs/47334152259) | [47334160385](https://github.com/unknown-100105/FinAI/actions/runs/47334160385) | Passed |
| Research Schema | — | [47334160431](https://github.com/unknown-100105/FinAI/actions/runs/47334160431) | Passed |
| Concept Bottleneck | — | [47334160402](https://github.com/unknown-100105/FinAI/actions/runs/47334160402) | Passed |

CI evidence covers automated contracts only. It does not verify Windows 11 interactive runtime, real market feeds, broker integration, exchange metadata, or production readiness.


## Dec 4 — minimum net-edge abstention floor

The standalone risk allocator and strict API request now accept optional `minimum_net_edge_bps` (default 0, bounded 0–100,000). Candidate net edge is calculated after caller-estimated costs; the allocator emits `NO_TRADE / NET_EDGE_BELOW_MINIMUM` unless net edge is **strictly greater** than the configured floor. This supplements the existing non-positive-edge gate and caller-defined confidence score floor. It does not estimate edge, calibrate confidence, validate cost inputs against a venue, or prove profitability. Regression coverage checks below/equal/above boundary and invalid/non-finite limits. Exact-head CI is pending until GitHub Actions completes.
true

## Dec 5 — normalize unknown market-data status to unavailable

- The risk allocator now accepts only the explicit status vocabulary VALID, STALE, MISSING, and UNAVAILABLE. Any other caller/provider label is normalized to UNAVAILABLE before it can be echoed or considered for sizing.
- Unknown labels fail closed with NO_TRADE / MARKET_DATA_STALE_OR_MISSING, zero units and zero newly allocated risk.
- Regression: test_unrecognized_market_data_status_is_normalized_to_unavailable_and_abstains.
- Commits: allocator 210c063db89ac40803fe014ab7992733770f1a7e; regression c2f20f662cd11f7fae8997690523ef21237c5ac2.
- This is status-vocabulary hardening only. It does not authenticate feed identity, timestamps, exchange sequence, clock synchronization or provenance. Omitted observed_at still leaves VALID as a caller assertion; real market-data adapters remain external.
- Exact-head CI is pending; do not mark this change verified until push and PR workflows complete.


## Dec 5 implementation — shared aggregate new-notional cap

- Added `max_new_notional_percent` (default 100%, bounded above zero through 100%) to the deterministic portfolio risk allocator and strict risk-budget API.
- Candidate sizing now shares one aggregate notional allowance across the ranked candidate batch, in addition to the existing per-position cap and shared stop-risk budget. Higher net-edge candidates consume the allowance first; later candidates abstain when no valid quantity step fits.
- Response reports the configured cap and remaining new-notional allowance. This is explicitly a cap on **new candidates in this request**, not a measure of existing holdings or a substitute for issuer/sector/correlation controls.
- Added unit tests for shared cap exhaustion, ranking, invalid bounds and API integration.
- Code/test commits: `bd8133c`, `e95689b`, `02508c5`.
- Exact-head CI must pass before this tranche is marked tested/verified. No local test execution or runtime verification is claimed in this run.


## Dec 5 implementation — per-candidate notional ceilings

- The deterministic risk allocator now accepts an optional candidate-level `max_position_percent`. The effective candidate ceiling is the stricter of that value and the portfolio-wide ceiling; a candidate cannot raise the portfolio cap.
- The API schema exposes the optional field with strict positive bounds. Allocation responses report `effective_max_position_percent` so callers can audit which ceiling applied.
- Regression coverage checks stricter candidate caps, attempted candidate overrides of the portfolio cap, and invalid/non-finite candidate limits.
- This is a notional ceiling for each candidate, not sector/issuer/correlation-aware exposure and not exchange margin validation. It remains a research/paper sizing aid; no broker orders are created.
- Commits: allocator `ad985618f1fdaa325d659ecf6242d8c0d8b7ad51`, API `9b2bf6455a16ea50fbf584afb5ac2a5cb5339913`, tests `c3170a8705bef9c46e530c1b5a4d41523adc9b07`.
- Exact-head CI is pending for this tranche; do not mark it verified until Core Validation and Full Python Regression pass on the exact final head.


## Dec 5, 2026 — optional instrument tick-size guard

- Added optional candidate `tick_size` to the deterministic risk allocator and strict API schema.
- When supplied, both entry and stop prices must be integer multiples of the declared tick (with floating-point tolerance); invalid/off-tick inputs are rejected before sizing. The supplied tick is echoed in allocation output for auditability.
- Backward compatibility: omitted tick size does not guess an instrument's venue tick. The caller-supplied value is not authenticated against exchange contract metadata, and this does not replace price/quantity validation by a trusted market-data adapter.
- Regression tests cover off-tick entry, off-tick stop, valid fractional tick, output echo and invalid tick.
- Commits: allocator `d4eaa96`, API `4fb2660`, tests `6f38ab4`.
- Exact-head Actions must be checked before this tranche is marked CI-verified. No live execution or external market feed was enabled.


## Dec 5 implementation — candidate-level stop-risk ceilings

- Added optional `max_risk_percent` to each risk-budget candidate and its strict API schema. The allocator limits that candidate's stop-risk allocation to the lesser of the shared remaining portfolio risk and the configured percentage of account equity.
- The ceiling only tightens allocation; it cannot enlarge the portfolio risk budget. Response exposes `effective_max_risk_percent`; omitted values preserve prior behavior.
- Regression coverage includes multiple candidates under individual ceilings, a cap too small to fit one quantity step (fail-closed NO_TRADE), invalid/non-finite bounds, and API schema validation.
- This is a deterministic per-candidate stop-risk cap, not correlation, issuer/sector concentration, margin or exchange contract validation. Confidence remains an uncalibrated caller score; multipliers/steps remain caller supplied.
- Exact code and CI status must be tied to the new head after Actions complete; no local test execution is claimed by this GitHub-only change.


## Dec 5 implementation — finite expected-edge API contract

- Corrected `RiskBudgetCandidate.expected_edge_bps` to be an explicitly typed `FiniteFloat` field. Previously the Pydantic declaration used `Field(...)` without a type annotation, so the strict request schema did not reliably model/validate the edge input as intended.
- Added an API-model regression asserting the parsed value is present in `model_dump()` and non-finite input is rejected.
- Commits: schema `8d31707657b044229b1908b7f56df9840849d13e`; regression `9f63ea51b392b6aef1282c104f58899bb040ef3d`.
- This is schema correctness only; it does not authenticate the edge estimate or make confidence calibrated. Exact-head CI is pending and no test pass is claimed until Actions runs on the resulting branch head.


## Dec 5 — model taxonomy API

- Implemented `GET /api/v1/models/taxonomy` with the complete 32-category reference list, per-category applicability status and rationale. This is explicitly a catalogue, not a claim that every family is installed.
- Preserves `stair`, `STAI` and `EPO` as unresolved literal terms; equity, IPO and options remain separate.
- Added API assertions and included selector/taxonomy tests in Core Validation. Await exact-head CI before marking tested/verified.


## Dec 5 — risk preview derives open risk from the paper ledger

- The preview API no longer trusts a caller-supplied open-risk figure as its source of truth. It reads persisted positions, stops and multipliers through one ledger snapshot.
- If any open position lacks stop-risk metadata, the preview returns HTTP 409 with the unprotected symbols and does not produce a sizing result. Empty ledgers derive zero open risk from the ledger itself.
- The legacy optional `open_risk_amount` request field is retained only as a compatibility assertion; if present and unequal to the ledger-derived amount, the request is rejected. The allocator always receives the ledger value.
- Regression coverage includes fee-inclusive persisted risk, empty-ledger behavior, unprotected positions and forged caller values.
- This strengthens the preview only; paper BUY atomic enforcement remains a separate ledger transaction. Long-only stop assumptions, caller-provided multipliers, gaps/fees/tax/FX omissions and absent exchange contract validation remain explicit limitations.
- Exact-head CI is required before marking this tranche tested or verified.


## Dec 5 implementation — stop-fill cost reserve in candidate risk sizing

At branch head `adfa899dc428ac4851779da4615528e9373a2ede`, the deterministic candidate allocator accepts optional `stop_execution_cost_bps` (default 0). It reserves the caller-estimated cost on stop notional per unit in addition to entry-to-stop distance, so the shared risk budget sizes fewer units when a stop fill is expected to incur costs. The strict API schema exposes the field; the response reports both the rate and per-unit reserve. Unit regressions cover reduced sizing, the risk ceiling and invalid/non-finite bounds.

This is a conservative configurable reserve, not an exchange-derived cost model. It does not model gaps, market impact, partial fills, taxes, FX, borrow, funding or venue-specific fees. Keep it distinct from `estimated_cost_bps` used for net-edge ranking to avoid double counting. Exact-head Core Validation was queued at the time of this update; do not mark the tranche verified until all required exact-SHA push and PR workflows complete. No local test execution is claimed.

## Dec 5 — explicit batch decision summary for risk allocation

- The deterministic portfolio allocator now reports decision_summary (HALTED, READY, or NO_TRADE) and tradeable_candidate_count in addition to its legacy status field.
- This removes an ambiguity where an active, non-halted request containing only stale-data/cost/confidence/risk abstentions still reported legacy status ALLOCATED. Existing clients retain that field unchanged; new clients can rely on the explicit decision summary.
- Added regressions for an all-abstain batch and a mixed batch with one eligible candidate.
- Commits: allocator 0199294; tests 09974e2.
- Exact-head CI must complete before this tranche is marked verified. No local test execution is claimed. This summary does not alter sizing math or authenticate caller-supplied edge/confidence/data provenance.


## Dec 5, 2026 — risk allocator decision semantics and exact-head CI

- Exact implementation head: `b094952df54419335cd8fe733fb0ec899027888a` on `work/finai-completion-research`.
- The allocator now exposes `decision_summary` (`HALTED`, `READY`, or `NO_TRADE`) and `tradeable_candidate_count`, while retaining legacy `status` for compatibility. This distinguishes a genuinely tradeable batch from an all-abstain batch when the kill switch is inactive.
- Added regressions for an all-abstain batch and a mixed batch with one eligible candidate. This is decision reporting, not a change to sizing math, confidence calibration, or feed authentication.
- Exact-head GitHub Actions completed successfully: [Core Validation #1445](https://github.com/unknown-100105/FinAI/actions/runs/47531434302), [Full Python Regression #1285](https://github.com/unknown-100105/FinAI/actions/runs/47531434291), [Knowledge Substrate #1116](https://github.com/unknown-100105/FinAI/actions/runs/47531434298), [Research Schema Checks #851](https://github.com/unknown-100105/FinAI/actions/runs/47531434292), and [Concept Bottleneck Research #542](https://github.com/unknown-100105/FinAI/actions/runs/47531434217) all report success.
- The workflow lookup verifies these named workflows at this SHA; this is CI evidence, not Windows runtime, real-market, hosted-inference or broker verification.
- Remaining material gaps include authenticated live feed provenance, exchange-sourced contract/tick/lot/margin metadata, correlation/sector/issuer concentration across existing holdings, complete costs and settlement, validated out-of-sample performance, full attribution, hosted inference capacity/failover, and Windows 11 hands-on runtime testing. Live brokerage remains disabled.


## Dec 6, 2026 — margin-aware candidate sizing exact-head CI reconciliation

- PR #27 currently reports branch head `6c94941087f42c7443ce4381fdc5fbb3338ffa3c` (base `main`; PR remains draft/open/unmerged). The branch and PR metadata were re-read before this update.
- Caller-supplied margin-aware candidate sizing is implemented in `trading_intelligence/risk_budget.py` and exposed through the strict API. A margin-bearing candidate requires request-level `available_margin_amount`; shared margin is consumed in descending net-edge order and quantities round down to `quantity_step`. Missing budget and exhausted budget fail closed.
- Exact-head Actions for `6c94941087f42c7443ce4381fdc5fbb3338ffa3c` completed successfully on both events:
  - Push: [Core Validation #1466](https://github.com/unknown-100105/FinAI/actions/runs/47576945612), [Full Python Regression #1306](https://github.com/unknown-100105/FinAI/actions/runs/47576945602), [Knowledge Substrate #1137](https://github.com/unknown-100105/FinAI/actions/runs/47576945574).
  - Pull request: [Core Validation #1467](https://github.com/unknown-100105/FinAI/actions/runs/47576950687), [Full Python Regression #1307](https://github.com/unknown-100105/FinAI/actions/runs/47576950710), [Knowledge Substrate #1138](https://github.com/unknown-100105/FinAI/actions/runs/47576950762), [Research Schema #862](https://github.com/unknown-100105/FinAI/actions/runs/47576950680), [Concept Bottleneck #553](https://github.com/unknown-100105/FinAI/actions/runs/47576950699). All returned `completed/success`.
- This verifies the current PR head's automated workflow families; it does not establish Windows interactive runtime, external feeds, broker integration, exchange margin correctness or production readiness. Margin inputs remain caller/provider estimates. Candidates without margin metadata are not constrained by the optional margin budget.
- Live brokerage remains disabled. No credentials, paid services or live orders were used. `main` remains untouched; PR #27 remains draft and unmerged.


### Dec 6 — explicit margin metadata completeness gate

The risk-budget candidate now has `margin_required` (strict boolean, default false for existing cash/legacy callers). If true, missing `initial_margin_per_unit` or missing request-level `available_margin_amount` is rejected before allocation. This closes the accidental path where a caller could mark a derivative as margin-required conceptually but omit both margin inputs and still receive unconstrained sizing. It remains caller-declared metadata, not exchange instrument discovery. Tests added for both missing-input cases and strict API typing; exact-head CI is required before verification.


## Dec 6 implementation — optional existing-plus-new gross exposure ceiling

- The allocator supports an opt-in `max_total_exposure_percent` and requires an explicit existing exposure snapshot; unknown holdings are never treated as zero.
- The API derives gross exposure from supplied open positions (quantity × average cost × caller-supplied multiplier) and checks any separately supplied amount against that snapshot.
- New candidates share only remaining gross headroom after existing holdings and the separate new-notional budget; quantity steps round down and exhaustion abstains.
- Regression coverage includes shared headroom, exhausted cap, missing snapshot and API derivation.
- Boundary: caller-supplied snapshots/multipliers are not authenticated. Gross notional is not correlation/beta/delta/VaR or sector/issuer concentration. Exact-head CI is the verification gate.
\n\n## Dec 6, 2026 — caller-declared group exposure cap\n\nThe risk-budget allocator now supports an optional shared `max_group_exposure_percent`. Callers must provide an explicit `existing_group_exposure_amounts` map and assign every candidate to a group that is present in that map. The shared group allowance is consumed in the same deterministic net-edge ranking order as the other risk/notional budgets; quantities still round down to the declared step. Missing group snapshots fail closed rather than silently assuming zero. This is a generic caller-defined bucket control, not automated sector classification or a correlation model. Regression coverage is in `tests/test_trading_risk_budget.py`; exact-head CI must complete before marking this tranche CI-verified.\n


## Dec 6, 2026 — open-position-derived group exposure

- The standalone risk-budget API now accepts an `exposure_group` label on each supplied open position. When group caps are enabled, it derives existing grouped gross notional from the same open-position snapshot used for stop-risk aggregation.
- Missing group classification fails closed. A separately supplied group snapshot must exactly cover the same normalized group keys and match derived values within ₹0.01; it cannot understate existing group exposure.
- Added API regressions for derived group allowance, unclassified-position rejection and mismatched caller-supplied group snapshots.
- Scope remains bounded: labels and holdings are caller-supplied, one group dimension per request, no trusted issuer/sector master, no broker authentication and no concurrent-order atomicity. This is not yet an end-to-end portfolio pre-trade gate.
- Commits: `231b929` (API), `4e13325` (tests), `fc78cce` (risk-budget documentation). Exact final branch head and CI must be recorded after all changes; do not infer verification from earlier heads.


## Dec 6, 2026 — strict margin metadata sizing gate

The standalone risk-budget API now supports request-level
`require_margin_metadata=true`. In this mode a shared
`available_margin_amount` and a positive `initial_margin_per_unit` are
mandatory for every candidate. This closes the omission path where a leveraged
candidate could otherwise be sized without consuming the optional shared
margin budget. The default remains false for backward compatibility; callers
must explicitly enable it when the batch contains instruments requiring
margin. This is still based on caller estimates, not authenticated exchange
margin rules.

- Implementation commits: `f31d4ee` (allocator), `1dfcf5d` (strict API
  field), `5956354` (domain regression tests), `bc8a64a` (documentation).
- Exact latest documentation head: `bc8a64a47ea10faf8f4a5a2dc7d633dc79a7959e`.
- At last exact-head lookup, Knowledge Substrate push and PR checks passed;
  Core Validation and Full Python Regression were in progress; Research
  Schema PR check passed; Concept Bottleneck PR check was in progress.
  **The tranche is pending exact-head completion; no full CI pass is claimed.**


## Dec 6, 2026 — risk-budget kill-switch input contract

- `PortfolioRiskBudgetRequest.kill_switch_active` is now strict-boolean validated. String and integer coercion is rejected; explicit JSON `true`/`false` values remain accepted.
- Regression coverage includes `"false"`, `"true"`, `"yes"`, `0`, `1`, `null`, and explicit boolean acceptance.
- This is an API schema guard only. It does not replace the persistent paper-ledger pause/kill switch and does not enable live execution.
- Commits: API `2fef186d9335a355d628e9b4ff820d650ccfae19`; tests `86a70925fea81a606510de8964d33204a8fccfde`; documentation `ff8513ef1a638af5753a2d00e80155d257f50169`.
- Exact-head CI is required; connector-based editing did not execute local tests. Do not mark this tranche tested/verified until the new head's push and PR workflows pass.


## Dec 7, 2026 — strict margin-required API gate exact-head CI

- Exact implementation head recorded by PR #27: `a74a18023e552e47b1587e53a023d5dc4da02d38`.
- The API request now uses strict boolean validation for `margin_required`; coercible strings such as `"yes"` are rejected rather than silently interpreted. Domain and API regressions cover missing margin inputs and invalid boolean values.
- Exact-head Actions completed successfully on both events. Push: Core Validation #1472, Full Python Regression #1312, Knowledge Substrate #1143. Pull request: Core Validation #1473, Full Python Regression #1313, Knowledge Substrate #1144, Research Schema #865, Concept Bottleneck #556. All returned `completed/success`.
- This confirms automated CI for this exact code head only. It does not verify exchange margin correctness, real feeds, broker execution, Windows interactive runtime, hosted inference capacity or production readiness. Margin requirements remain caller-declared and estimates remain caller-supplied; no live orders or paid resources.
- PR #27 remains draft/open/unmerged; `main` untouched. Preserve literal `stair` and `STAI`; keep `EPO` unresolved.



## Dec 7 implementation — strict exposure-group identity

- The standalone portfolio risk allocator now requires candidate `exposure_group` values and existing exposure-snapshot keys to be actual text strings. It no longer coerces booleans, numbers, lists or other objects into group labels.
- Text labels are still trimmed and uppercased before matching, preserving the existing normalization behavior and rejecting collisions after normalization.
- Why this matters: group caps are caller-declared concentration controls. Coercing a malformed value such as `True` into `"TRUE"` could make an invalid classification appear to match a configured bucket. This change makes the domain boundary fail closed instead.
- Regression coverage added for six non-text candidate values, four non-text snapshot-key values, and valid normalization.
- Commits: allocator `0058921ce4acb047ea0366e455daa6e841b4421f`; tests `5caab7dc86c0f7b474c75f66f84baee412fb1050`.
- Exact implementation/test head at this point: `5caab7dc86c0f7b474c75f66f84baee412fb1050`. CI must complete for this exact head before this tranche is marked CI-verified. No local execution is claimed by the GitHub-only workflow.
- Boundary: this validates identifier types and normalization only. It does not authenticate sector/issuer membership, derive correlations, or provide a broker pre-trade control. Live brokerage remains disabled.


## Dec 7 follow-up — strict API boundary for exposure-group identifiers

- The domain allocator already rejected non-text exposure-group labels, but the FastAPI/Pydantic boundary could coerce malformed values before the domain validator saw them.
- RiskBudgetCandidate.exposure_group and PaperOpenPosition.exposure_group now use strict string validation.
- PortfolioRiskBudgetRequest now inspects the raw existing_group_exposure_amounts mapping before Pydantic key coercion and rejects non-string keys. This prevents boolean/numeric keys from being silently converted into textual group identifiers.
- Added API regression cases for booleans, integers, floats, lists/dicts in candidate and open-position group fields, and booleans/numeric/null snapshot keys.
- Implementation commit: d0940818b7f122286efa2bf3602020c4c91d8ffd.
- Test commit: 19f5e8fd5860feed49b76cfbf962c98981ee84be.
- Exact test-head Actions lookup: push Knowledge Substrate Research is in progress (run 47723432832); no pull_request run was returned at lookup. Combined commit status returned no statuses. This change is committed but not yet CI-verified. No local test execution is claimed.
- Boundary: this validates the representation/type of a caller-declared group label only. It does not authenticate group membership or establish issuer/sector/correlation exposure. No broker execution or external data source is involved.

## Dec 7 implementation — issuer-aware paper risk preview

- Added optional candidate-specific `max_position_percent` (tightening only) and `issuer` fields to the paper risk-preview contract.
- When the persisted issuer ceiling is active, missing issuer labels fail closed, existing issuer breaches block the preview, and remaining issuer headroom becomes a per-candidate notional ceiling.
- Duplicate candidates for the same normalized issuer are rejected for this tranche so two candidates cannot independently consume the same issuer allowance.
- Response exposes persisted issuer controls. The endpoint remains preview-only and creates zero orders.
- Regression coverage added for issuer headroom, missing classification, existing breach, duplicate issuer candidates and candidate cap tightening.
- Files: `app/main.py`, `tests/test_paper_risk_budget_preview.py`, `docs/PAPER_STOP_RISK_BUDGET.md`.
- Exact code/test/doc commits: `eb30f95170cd9d456ceaa36495a86813b20d9d3d`, `d792e6a030414fc635b0da36a51e6e36444f648a`, `16ac0a253220c66a720322e28cc24a58fd5a2026`.
- Exact-head CI is pending; no test pass or Windows runtime verification is claimed. Issuer metadata remains user-supplied and non-authoritative; this preview does not reserve risk atomically for subsequent orders.


## Dec 7 addition — task-based model selector

| Capability | Implemented | Tested | Integrated | Verified / limitation |
|---|---|---|---|---|
| Task-based engine selection API | Yes: `GET /api/v1/trading-intelligence/model-selection` | Regression file added: `tests/test_model_selection.py` | Trading Intelligence API router | Exact-head CI has not yet returned for this tranche |
| Recommended / Best for Me profile | Yes: BALANCED default; FAST, RESEARCH and OFFLINE profiles | Profile/safety contract cases added | API response includes rationale and hardware policy | No dynamic hardware probe, no benchmark evidence and no model inference |
| Deterministic-first task families | Yes: risk, screening, volatility, optimization, causal/graph research, multilingual explanation, anomaly research | Registration and selection tests added | Read-only selector endpoint | Statistical/ML/causal families are registry choices or research alternatives, not all trained production models |
| Optional hosted language specialist | Routing contract only | Provider-availability branch tests added | Model-selection response | Caller-supplied availability is not a health check; no provider adapter/capacity is supplied |

The new selector does not resolve the full hosted model-orchestration requirement, 32-category taxonomy evaluation, technology explorer UI, multilingual evaluation corpus, or measured resource/quality benchmarks. No benchmark claims are made. `stair`, `STAI` and `EPO` remain preserved as unresolved terminology.

## Dec 7 exact-head CI reconciliation — `a74a18023e552e47b1587e53a023d5dc4da02d38`

The latest branch head recorded in PR #27 is `a74a18023e552e47b1587e53a023d5dc4da02d38` (strict boolean validation for `margin_required`). GitHub Actions was re-queried for this exact SHA:

| Event | Workflow | Result |
|---|---|---|
| push | Core Validation | success |
| push | Full Python Regression | success |
| push | Knowledge Substrate Research | success |
| pull_request | Core Validation | success |
| pull_request | Full Python Regression | success |
| pull_request | Knowledge Substrate Research | success |
| pull_request | Research Schema Checks | success |
| pull_request | Concept Bottleneck Research | success |

This verifies the repository's configured workflow set on this exact head; it does not verify real market data, exchange metadata, broker integration, hosted inference capacity, performance profitability, or an interactive Windows 11 runtime. The connector provides workflow status but not a local execution environment, so no local test run is claimed. Continue to keep the PR draft/unmerged and `main` untouched.

The Dec 7 risk-preview and margin work remains subject to the limitations recorded above: caller-supplied classifications and margin estimates are not authoritative exchange data; no atomic reservation for multiple independent previews; live brokerage disabled. Preserve literal `stair` and `STAI` unresolved; `EPO` remains unresolved.


## Dec 7 CI triage — model-selection package resolution

- Exact head `6657b10c2ef5a3456f32eb6ee90cc4bdbf6d032a` passed Core Validation, Knowledge Substrate, Research Schema and Concept Bottleneck workflows, but Full Python Regression failed 3 model-selection tests (1,037 passed).
- All failures were `KeyError: availability`. The repository selector source did return this field; investigation identified a packaging hazard: `finai_intelligence` was an implicit namespace package and could lose import precedence to an installed distribution with the same top-level name.
- Added explicit `finai_intelligence/__init__.py` exporting the repository selector, then added a regression asserting that the imported module resolves to this checkout's source file.
- Fix commit: `a2e3cd023f288d7647ef37b1fe031344cd887c29`; regression commit: `a43ebb8d04847c4e012090894fd491fb56c68bf8`.
- At the time of this update, exact-head Actions runs for `a43ebb8d04847c4e012090894fd491fb56c68bf8` had not yet appeared. **Do not mark the fix CI-verified until the new Full Python Regression and other required workflows complete successfully.**
- No local test execution is claimed. The model selector remains a deterministic-first routing contract; no hosted inference provider, health registry, capacity or performance benchmarks are thereby implemented.


## Dec 7 exact-head reconciliation — `d58171b86f7016f8460bc822419a1d71f306c292`

The earlier Dec 7 model-selector pending note above is superseded by subsequent branch history and this exact-head evidence.

- Latest confirmed PR branch head at reconciliation: `d58171b86f7016f8460bc822419a1d71f306c292` (documentation-only commit recording the paper risk-preview syntax repair; its parent contains the source repair).
- Source repair: `6e60cee419ce1b352550c9cc2ebfc860644690ec` removed a dangling outer `except ValueError` from `app/main.py`. The sector and non-sector preview branches retain their local exception translation to HTTP 422. The invalid handler had prevented Python parsing and caused collection failures; the repair does not alter sizing logic.
- Exact-head push workflows all completed successfully:
  - [Core Validation #1588](https://github.com/unknown-100105/FinAI/actions/runs/47704940771)
  - [Full Python Regression #1428](https://github.com/unknown-100105/FinAI/actions/runs/47704940800)
  - [Knowledge Substrate #1259](https://github.com/unknown-100105/FinAI/actions/runs/47704940830)
- Exact-head pull_request workflows all completed successfully:
  - [Core Validation #1589](https://github.com/unknown-100105/FinAI/actions/runs/47704947268)
  - [Full Python Regression #1429](https://github.com/unknown-100105/FinAI/actions/runs/47704947262)
  - [Knowledge Substrate #1260](https://github.com/unknown-100105/FinAI/actions/runs/47704947246)
  - [Research Schema Checks #920](https://github.com/unknown-100105/FinAI/actions/runs/47704947256)
  - [Concept Bottleneck Research #611](https://github.com/unknown-100105/FinAI/actions/runs/47704947305)
- This verifies the configured CI workflows on this exact documentation head. It is not a claim of Windows interactive runtime verification, live-feed correctness, exchange contract/margin validation, hosted inference availability, profitability, or production readiness.
- Existing paper risk preview is still a preview: it does not reserve exposure for later orders. Paper BUY enforcement remains a separate ledger transaction path; classification labels and margin inputs remain user/caller supplied rather than exchange-authenticated.
- Keep PR #27 draft/open/unmerged; `main` untouched. No live brokerage activity, paid resources or provider credentials.


## Dec 7 implementation — mathematically valid correlation matrices

- Added positive-semidefinite (PSD) validation to the caller-supplied portfolio correlation guard. Symmetry, finite bounds and unit diagonal are not sufficient: pairwise-valid coefficients can still describe an impossible joint correlation matrix.
- Uses a dependency-free Cholesky-style PSD check with a documented floating-point tolerance; valid singular PSD matrices remain accepted.
- Regression coverage includes an indefinite 3×3 matrix and a singular PSD matrix.
- Commits: `c768965571d5e316d01d1631e5397976b671de62` (domain), `7ec9c8d7abe80fe100f49303624ab98fae4c324d` (tests), `22ddc27c57f824052d354cc74844ac963637e3f8` (documentation).
- Exact current head: `22ddc27c57f824052d354cc74844ac963637e3f8`. Push and PR Core/Full Regression are queued or running; Knowledge Substrate has passed. Do not mark this change fully verified until every required exact-head workflow completes.
- The guard still consumes caller-supplied estimates. PSD validity does not establish freshness, point-in-time alignment, sample adequacy, provenance, causality or portfolio safety; no order is placed.

## Dec 7 PSD fixture CI triage

The documentation head `22ddc27c57f824052d354cc74844ac963637e3f8` exposed a test-fixture defect, not a reason to weaken the PSD guard:

- Core Validation failed in `tests/test_trading_correlation_guard.py::test_correlation_guard_blocks_high_positive_and_negative_pairs`.
- Full Python Regression failed the same test (1,055 passed, 1 failed); Core's backend-keyless job reported 793 passed, 1 failed.
- The fixture used pairwise coefficients `[[1, .95, .1], [.95, 1, -.97], [.1, -.97, 1]]`. Although each pair lies in [-1, 1], the matrix is not positive semidefinite, so rejection is correct.
- The current branch test fixture has been corrected to `[[1, .95, -.89], [.95, 1, -.97], [-.89, -.97, 1]]`, which preserves the intended high-positive/high-negative pair assertions while satisfying the joint PSD constraint. The separate indefinite-matrix test remains and must continue to reject impossible inputs.
- The exact-head Core and Full Python Regression workflows must be rerun on the next branch head before this correction is considered verified. No local test run is claimed.

Do not remove PSD validation or loosen its numerical tolerance to accommodate an impossible fixture. This remains a screening guard over caller-provided estimates, not an authenticated correlation estimator or atomic portfolio exposure control.


## Dec 8 — paper-order idempotency includes classification intent

- Paper-order idempotency now includes optional normalized sector/issuer labels in the request fingerprint, in addition to the existing symbol, side, quantity, price, fee and protective-stop identity.
- A true retry with identical metadata remains an idempotent replay. Reusing the same client order ID while changing issuer or sector now returns the existing conflict response (HTTP 409) instead of silently replaying an order while ignoring the changed classification.
- Legacy fingerprint compatibility is preserved for orders that do not provide classification metadata; the established stop-only fingerprint remains unchanged.
- Regression coverage is in `tests/test_paper_trading.py::test_api_order_idempotency_conflicts_when_classification_changes`.
- This is request-intent consistency, not verification that user-supplied classifications are authoritative. Sector/issuer authenticity and point-in-time reference data remain external.
- Code/test commits: `1e12ffcb4247197bc4d338902a3a5c5fd34b289e`, `2ce9a9189e14d7c4a372ab4dc96c08b0578806ea`. Exact-head CI is pending; no pass is claimed yet.


## Dec 8 CI startup failure — exact head 49371bc977c1e1d7ca9ead13544bd348b1da76d7

- PR-event Core Validation run [47900219231](https://github.com/unknown-100105/FinAI/actions/runs/47900219231) and Research Schema run [47900212795](https://github.com/unknown-100105/FinAI/actions/runs/47900212795) both completed with `startup_failure` and returned zero jobs. This is not a test failure and provides no code verification.
- Push-event Knowledge Substrate run [47900001068](https://github.com/unknown-100105/FinAI/actions/runs/47900001068) was queued at inspection time.
- The implementation commits `1e12ffcb4247197bc4d338902a3a5c5fd34b289e` and `2ce9a9189e14d7c4a372ab4dc96c08b0578806ea` add classification-aware idempotency and an API regression. The regression currently covers changed issuer; the follow-up extends it to changed sector as well.
- No exact-head Core/Full regression success is claimed. Inspect GitHub Actions startup configuration/availability before interpreting an empty job list as a pass. No local test run is claimed.

### Dec 8 — opposing positions retain gross group concentration

Added a regression proving that LONG and SHORT candidates assigned to the same normalized exposure group consume one shared gross-notional ceiling. A higher-ranked long can exhaust the group's allowance; the short is then explicitly `NO_TRADE / GROUP_EXPOSURE_CAP_EXHAUSTED`. The allocator does not net opposing legs or infer hedge effectiveness from direction. This remains a caller-declared grouping, not an authenticated issuer/sector classification or correlation model. The test is committed; exact-head CI is required before marking it verified.


### Dec 8 exact-head verification — gross group concentration regression

The implementation head `066fb32bae926bbc9311758a8b99d9258fb70e13` completed all five applicable PR workflow families successfully:

- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/47913331671): success.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/47913331690): success.
- [Knowledge Substrate Research](https://github.com/unknown-100105/FinAI/actions/runs/47913331682): success.
- [Research Schema Checks](https://github.com/unknown-100105/FinAI/actions/runs/47913331675): success.
- [Concept Bottleneck Research](https://github.com/unknown-100105/FinAI/actions/runs/47913331807): success.

Push-event Core Validation, Full Python Regression and Knowledge Substrate also passed (runs 47913323347, 47913323337 and 47913323384). This verifies the gross group concentration regression on that exact implementation head. It does not verify any subsequent documentation-only commit.

**Boundary remains:** exposure groups and existing group exposure are supplied by the caller. This allocator does not authenticate sector/issuer membership, calculate correlations from holdings, or atomically reserve exposure across concurrent orders. Opposing LONG/SHORT directions are conservatively counted gross, not assumed to hedge.


### Dec 8 implementation — canonical paper concentration labels

- Paper-ledger sector and issuer labels are now canonicalized to uppercase after whitespace normalization. Case variants such as `Technology`, `technology`, and ` TECHNOLOGY ` resolve to one grouping key instead of appearing as separate concentration buckets.
- This affects persisted paper-position concentration aggregation and the existing concentration-limit enforcement path, which already reads the same normalized metadata during the order transaction.
- Added focused regressions for aggregation across differently cased sector/issuer labels and Unicode case normalization.
- Added the regression file to Core Validation so it is exercised in the keyless CI workflow.
- Commits: implementation `0fb63cc8b67ffc239c70a0732cb3dccebdf23a59`; tests `5bd3dc72adacdd9a69cc9ce7a428976a94b4342c`; Core CI inclusion `df8e5a1d06a14e9bf705b4bb586423c9d5197135`.
- Exact current branch head at documentation update: pending the documentation commit below. CI for the new source/test/CI changes must be checked on the final exact head; no pass is claimed yet.
- Boundary: classifications remain user-supplied, not exchange-verified. This prevents case-variant bucket splitting; it does not establish correct issuer/sector identity, historical classification, or correlation-aware risk. Paper trading only; no live broker execution.


### Dec 8 follow-up — legacy SQLite classification normalization

The paper ledger now canonicalizes persisted sector/issuer labels while calculating both displayed concentration and projected BUY enforcement. This is deliberately done on read, not only at metadata-write time, because databases created by older releases may contain mixed-case labels that bypass newer write normalization.

Regression `test_legacy_mixed_case_metadata_is_aggregated_for_status_and_buy_gate` injects legacy rows directly, confirms that `Technology` and ` technology ` are one exposure bucket (and case variants of an issuer are one bucket), then verifies that the aggregate breaches a 15% configured cap and blocks a further BUY.

- Source commit: `5fbf60ef4ee63bef0a114c9f5def9228b62cc1d2`
- Regression commit: `e1a8991e781f5507088bef9871f1ec444ad49eaf`
- Core Validation already includes `tests/test_paper_trading.py`.
- Exact-head CI is pending; no local runtime execution is claimed.
- This remains user-supplied classification data. It does not authenticate issuer/sector identity, derive correlations, or reserve risk atomically across independent concurrent order requests.


## Dec 8 CI repair — canonical paper concentration labels

The exact head `520b94c7088d96142813be833c7fee553a3d2b45` exposed three stale assertions in the paper backup/risk tests: concentration labels are intentionally stored and returned as canonical uppercase grouping keys, so expecting display-case strings was inconsistent with the case-insensitive aggregation contract. Updated restore, persistence and API assertions to expect canonical values (`TECHNOLOGY`, `ABC HOLDINGS`, `ABC LTD`). This changes test expectations only; it does not weaken or alter the concentration guard. The previous head had 803 passed and 3 failed in Full Python Regression; Core failed on the same three assertions, while frontend build, Windows launcher parse, RAG and Knowledge Substrate passed. The new test-only head requires fresh exact-head Core and Full Regression CI before it is marked tested/verified. Labels remain caller-supplied and unauthenticated; canonicalization prevents case-based bucket splitting, not false classification.


## Addendum — expanded task-aware model routing (2026-12-08)

The selector now distinguishes AI/model families from trading strategy styles and includes explicit task contracts for strategy suitability ranking, deterministic options pricing/Greeks, arbitrage net-edge/data-quality screening, chronological backtest validation and event/news context. The event-context route reports `SOURCE_UNAVAILABLE` unless a future configured source path is added; it does not manufacture news or sentiment. Each task exposes alternatives, validation criteria, resource measurements as `NOT_MEASURED`, and an override that cannot bypass risk/policy controls.

This is a selection registry only. It does not claim that calibrated suitability, exchange-connected option analytics, synchronized cross-venue arbitrage, point-in-time event data or all model alternatives are implemented. The expanded selector's automated regression tests are included in the branch; exact-head CI must be checked after the commits below.

## Dec 8 — exact-head CI reconciliation (gross group concentration)

- Code/test head: `066fb32bae926bbc9311758a8b99d9258fb70e13`.
- The allocator regression for LONG and SHORT candidates in the same normalized exposure group is covered by the exact-head PR workflows below. Opposing directions consume the same gross-notional allowance; no hedge/netting benefit is assumed.
- Exact-head PR workflow results: Core Validation [47913331671](https://github.com/unknown-100105/FinAI/actions/runs/47913331671), Full Python Regression [47913331690](https://github.com/unknown-100105/FinAI/actions/runs/47913331690), Knowledge Substrate [47913331682](https://github.com/unknown-100105/FinAI/actions/runs/47913331682), Research Schema [47913331675](https://github.com/unknown-100105/FinAI/actions/runs/47913331675), Concept Bottleneck [47913331807](https://github.com/unknown-100105/FinAI/actions/runs/47913331807): **all completed successfully**.
- This is automated CI evidence for the exact code/test head, not local Windows runtime verification or real-market validation. Exposure-group membership and existing balances remain caller-declared/unverified. Correlation-adjusted holdings risk and atomic allocation-to-order reservation remain outstanding.
- No live brokerage execution, paid infrastructure or credentials. Keep PR #27 draft/open/unmerged and `main` untouched.


### Dec 8 — event-aware and arbitrage suitability gates

- Extended the deterministic strategy suitability registry with distinct long-term investing, event-driven, IPO event-driven, cross-venue, calendar, basis and funding-arbitrage styles. These are strategy styles, not AI model families.
- Event/IPO candidates abstain unless the candidate carries an explicit verified event-source assertion; IPO analysis is restricted to equity rather than being conflated with options.
- Arbitrage candidates abstain unless synchronized quotes are explicitly asserted valid. Funding arbitrage is crypto-only; calendar arbitrage is futures/options-only and remains subject to the existing derivative contract-metadata gate; basis arbitrage is futures/crypto-only.
- Added regressions for absent event/quote evidence, IPO asset separation, funding asset restrictions, calendar derivative gates and long-term style registration.
- Commits: implementation `2719be9`; regression tests `1228e4c`.
- These are caller/upstream assertions, not feed authentication. No live event/news source, venue synchronization, funding stream, contract master, margin, borrow, settlement or order routing is added by this tranche. Arbitrage and event strategies remain research/suitability candidates only.
- Exact-head CI for `1228e4c` must be checked before marking this tranche tested/verified; no local execution is claimed.


### Dec 9 — API integration for correlation-aware portfolio volatility

- Exposed the existing deterministic covariance/volatility diagnostic as `POST /api/v1/trading-intelligence/portfolio/correlation-risk`.
- Request contract accepts explicit signed portfolio weights, annualized volatility estimates, a complete symbol-keyed correlation matrix, an optional proposed candidate, and a maximum annualized portfolio-volatility ceiling.
- Candidate is evaluated together with existing positions; a breached ceiling returns `NO_TRADE` and identifies component volatility contributions.
- API rejects boolean numeric inputs; the domain engine rejects incomplete, asymmetric, out-of-range and non-positive-semidefinite matrices rather than imputing missing correlations.
- Added API tests for ordinary portfolio diagnostics, candidate-triggered limit breach, incomplete and non-PSD matrices, and boolean coercion.
- Evidence is caller-supplied research data only. It is not estimated from prices, fetched from the paper ledger, authenticated, calibrated, or atomically reserved against an order. It is an exposed risk-analysis endpoint, not yet a mandatory gate inside risk-budget allocation or paper-order commit.
- Exact-head CI must complete before this tranche is marked tested/verified. Live market data, exchange margin and brokerage execution remain unavailable/disabled.


### Dec 9 — strict correlation-preview request validation

- The correlation preview API now rejects unknown per-position keys (including misspellings) with HTTP 422 rather than silently ignoring them.
- If present, `candidate` must be a JSON boolean; string values such as `"true"` are rejected. This prevents ambiguous candidate markers from being silently treated as existing holdings.
- Added two API regression tests and documented the request contract in `docs/CORRELATION_AWARE_RISK_PREVIEW.md`.
- Commits: API validation `4287b0b6fcc1516d16552ecdfd39a5f92bcadb91`; tests `b4f46ae6f7f5157431a55bc06e2b1b97cb52ac25`; documentation `59db5b232cfabc1ef68272f84ed0c0baea979955`.
- Exact current head: `59db5b232cfabc1ef68272f84ed0c0baea979955`. The Actions workflow-run lookup returned no push or pull-request runs for this SHA; this tranche is committed but **not CI-verified**. Do not infer test success from the parent head.
- This remains a preview endpoint: no trusted market-data source, holdings/ledger integration, risk reservation, atomic paper-order enforcement or live execution. No live orders or paid services.


### Dec 9 — correlation contribution decomposition

- Added signed per-position volatility contributions and contribution percentages to the correlation-risk preview. Contributions are allowed to be negative for hedges; they sum to total portfolio volatility within a numerical tolerance.
- Added gross standalone volatility and the diversification ratio (gross standalone volatility / portfolio volatility); the ratio is explicitly `null` when total volatility is zero.
- Added API regressions for decomposition, signed hedge contributions and the zero-volatility boundary.
- Exact implementation commits: `0a06ae44c36745949b0764d6ab0beed35882c95b`, `9d026dd097c6386a268666db161d7edfec1a71a4`, `92b063a43a19fc8787523fc34f2f51e4b64d83b`, documentation `caebc2180c5167b26e1aa32bb02ac4f94fdcc123`.
- These are diagnostics from caller-supplied, unauthenticated inputs. They do not enforce portfolio risk limits during paper-order placement and are not a real holdings/covariance integration. Exact-head CI must pass before the new tests are marked tested/verified.


## Dec 9 — strict top-level correlation-risk API schema

- The standalone correlation-risk preview request now forbids unknown top-level fields through Pydantic's `extra=forbid` contract. Previously, a misspelled top-level key could be silently ignored while the request proceeded using a default/other field.
- Added an API regression that submits `max_annualised_volatility` alongside the valid `max_annualized_volatility` and expects HTTP 422.
- Added `tests/test_correlation_risk_api.py` to the Core Validation test command so this API contract is exercised by the focused keyless workflow.
- Commits: API `f2c4d0133c3d5107b3a28039468acb23e222f2ca`; regression `6a4ba5a6585f97f852ec2c22319f8150b7e86a8b`; CI inclusion / current head `96253515df1cbc0ed6a842756e1dfdefedd56ce4`.
- Exact-head push and PR workflow lookups currently return no runs; this tranche is committed but **not yet CI-verified**. Do not infer success from the prior head.
- Scope boundary: strict request validation does not authenticate supplied volatility/correlation estimates, derive them from trusted returns, or make the preview an atomic paper-order gate. No live execution.


### Dec 9 — correlation-preview freshness input hardening

- The candidate correlation-risk preview already abstains when its observation timestamp is missing, stale, timezone-naive or materially in the future. This tranche adds strict rejection of boolean `max_data_age_seconds` values before Pydantic can coerce `true` to numeric `1`.
- Added API regressions for a future observation (must return `NO_TRADE / MARKET_DATA_FRESHNESS_UNVERIFIED`, `FUTURE`) and a boolean age limit (HTTP 422).
- This is input-contract hardening only. The timestamp and all volatility/correlation estimates remain caller-supplied; the endpoint does not authenticate the source, independently calculate returns/covariance, or reserve portfolio risk atomically with paper orders.
- Exact implementation/test commits: `0236bcc2b33fd025067d1adb1ef113fe7be7ec84`, `928faf3c31c3e80bbed57578c69a0cc66347233e`. Exact-head CI must complete before these changes are marked tested/verified.


### Dec 9 — dependency-free historical covariance estimator

- Added `trading_intelligence/correlation_estimation.py` and `POST /api/v1/portfolio-risk/estimate-correlation`.
- The endpoint computes sample covariance from complete, aligned caller-supplied simple returns, annualizes volatility, and shrinks off-diagonal covariance toward a diagonal target using an explicit intensity in [0, 1]. It accepts 2–30 symbols and 20–5,000 observations per symbol; malformed, non-finite, boolean, misaligned and <= -100% returns fail closed.
- Added seven focused domain/API tests for matrix symmetry/diagonal, shrinkage behavior, constant series, invalid values and strict request fields.
- This provides a concrete statistical/econometric component rather than only an AI-model catalogue entry. It uses the Python standard library; no extra dependency, model download, GPU, provider key or recurring service.
- Limitation: caller-supplied returns are not authenticated or corporate-action adjusted; no missing-data imputation, optimal shrinkage fitting, regime stability, forecast, holdout validation, feed connection or atomic order gate is claimed. No benchmark or predictive-accuracy claim is made.
- Exact implementation commits: `9aff3bd92c91563fc233ec3bb1606480e7e83767`, `4e9b99e2458e766d12fde12b06b45f7a41f2fa28`, `0fe8866414dec2e51e39b71840d10ba37ca33598`, `3096d9bb2630fa381509b93f5836cafbaf81824b`. Exact-head CI must pass before this tranche is marked tested/verified.


### Dec 9 — historical correlation estimate freshness

- Implemented optional timezone-aware `observed_at` and bounded `max_data_age_seconds` on the historical return/correlation estimator API.
- Responses distinguish `STALE`, `RECENT_CALLER_ASSERTION`, and `UNVERIFIED_TIMESTAMP_NOT_SUPPLIED`; naive/far-future timestamps and invalid windows fail with 422.
- The endpoint explicitly returns zero orders and live execution disabled. This is a diagnostic freshness signal, not authenticated feed provenance or order authorization.
- Regression tests cover missing/stale/recent timestamp semantics, invalid timestamps and invalid age windows; the test file is now included in FinAI Core Validation.
- Status at authoring: implemented and CI-triggered; exact-head CI and full regression status must be confirmed before marking tested/verified.


### Dec 9 — exact-head CI regression triage and correction

- Exact branch head before correction: `0343569706d7245f4643520cca94b662f768b18d`.
- Exact-head push and PR Core Validation and Full Python Regression both failed on the same single assertion in `tests/test_correlation_estimation.py::test_estimator_api_exposes_method_and_no_live_execution_claim`. Core: 892 passed, 1 failed; Full Python Regression: 1,167 passed, 1 failed. Frontend build, Windows launcher parse and keyless RAG jobs passed; Knowledge Substrate, Research Schema and Concept Bottleneck passed.
- Root cause: the API's limitation text said the source was unauthenticated, while the regression expected the explicit phrase "not authenticated". The semantics were already correct, but the contract wording did not satisfy the asserted public response wording.
- Corrected the estimator limitation to state explicitly that the caller-supplied return source is not authenticated. No calculations or acceptance gates were changed.
- Fix commit: `a3af6ff1e94ad8d5587c7dd0741d2e91f271e69c`. Exact-head Actions must be rechecked; this correction is committed but not yet CI-verified.
- This fix does not authenticate feed provenance or make correlation estimates an atomic paper-order risk gate. No live execution.


### Dec 9 — explicit multi-leg options suitability identifiers

- Added a distinct options strategy registry for covered calls, protective puts, collars, long/short straddles and strangles, iron condors, butterflies, calendar/diagonal spreads and vertical spreads.
- These are trading structures, not AI model families. The suitability ranker uses qualitative regime-fit priors only; no accuracy or profitability claim is implied.
- Each named structure fails closed unless the request is in the OPTIONS asset class, contract metadata is verified, and the upstream leg-validation flag is explicitly true. This flag is still a caller assertion; exchange contract-master validation is outstanding.
- Added parametrized tests for all registered structures, missing leg metadata and cash-equity mismatch. CI must pass on the exact new head before this tranche is marked verified.
- Still outstanding: per-structure payoff/Greeks integration, assignment/exercise, margin offsets, expiry/settlement and exchange-specific contract validation.


## Dec 9 — option analytics numeric type hardening

- `trading_intelligence/options.py::_finite` now rejects Python booleans before float conversion. Python treats `bool` as a subclass of `int`; without this guard, `True` could be interpreted as a spot, strike, rate, expiry, volatility, fee or leg quantity of `1`.
- Direct-call regression tests cover all six numeric Black–Scholes arguments and the option strategy analyzer's numeric inputs, including an option-leg quantity.
- This is input-contract hardening only. It does not validate exchange contract metadata, exercise/assignment, margin offsets, market-data provenance or strategy profitability.
- Status: implemented and included in automated regression suites; exact-head CI must pass before marking tested. No local test execution is claimed.


### Dec 9 — explicit existing-portfolio volatility breach state

- The correlation-aware volatility diagnostic previously returned `WITHIN_VOLATILITY_LIMIT` whenever no new candidate was supplied, even when the existing portfolio's computed volatility exceeded the configured cap. The numeric `limit_breached` flag was true, but the top-level decision label was misleading for dashboard consumers.
- It now returns `LIMIT_BREACHED` with reason `EXISTING_PORTFOLIO_VOLATILITY_LIMIT` for an already-breached portfolio; candidate-inclusive breaches continue to return `NO_TRADE / CORRELATED_PORTFOLIO_VOLATILITY_LIMIT`.
- Added an API regression for the no-candidate breached state. This is a diagnostic-state correction only: it does not liquidate, reserve risk, or enforce an atomic paper-order gate.
- The underlying volatilities/correlations remain caller-supplied, unauthenticated estimates; compatible windows and point-in-time provenance remain caller responsibilities. Await exact-head CI before marking this tranche tested/verified.


### Dec 9 — correlation candidate freshness is now enforced by the API

- `POST /api/v1/portfolio-risk/correlation-preview` accepts `observed_at` and `max_data_age_seconds` for a marked candidate.
- Missing candidate timestamp fails closed as `NO_TRADE / MARKET_DATA_FRESHNESS_UNVERIFIED`; stale data fails closed as `NO_TRADE / MARKET_DATA_STALE_OR_MISSING`.
- Naive/far-future timestamps and boolean, non-finite, non-positive or over-24-hour age windows are rejected. Existing-holdings-only diagnostics remain available without a candidate timestamp.
- Recent timestamps are caller assertions only; source identity, exchange sequence, aligned return windows and data authenticity remain unverified.
- Regression coverage added for missing/stale/future/naive timestamps and invalid age limits. The endpoint remains preview-only and is not an atomic paper-order gate.
- Commits: API `bc69f89`, test coverage `a810694`, deterministic test timestamps `f39d977`, non-finite hardening `ac63eab`, non-finite regression `17d0287`, documentation `c6ec048`.
- Exact latest documentation head `c6ec0487c185546bb98439287d56d332234ff087`. Actions lookup currently returns no push or PR runs for this head; this tranche is committed but not CI-verified. Prior green CI for `ff7eabb` does not verify these changes.


### Dec 9 — correlation estimator freshness validation hardening

- The historical-return correlation estimator now rejects boolean, non-numeric, non-finite, non-positive and over-24-hour freshness windows; timezone-naive and materially future timestamps reject with HTTP 422.
- Added API regressions for boolean/NaN/infinity/range errors and invalid observation timestamps. The test file is already part of Core Validation.
- Implementation commit: `4c7f72264a8300a614ecd57db5771f41aec56c71`; regression commit: `2ea3013c481646d99402bf6bb532127329d7a751`.
- Status: implemented; automated CI for this exact head has not yet returned. Do not mark tested/verified until the Core and full regression workflows pass.
- Boundary: caller-supplied returns and timestamps remain unauthenticated; this is validation of metadata shape/range, not a trusted feed adapter or order gate.


### Dec 9 — correlation estimate decision contract

- `POST /api/v1/portfolio-risk/estimate-correlation` now returns an explicit decision alongside freshness: missing timestamp => `NO_TRADE / MARKET_DATA_FRESHNESS_UNVERIFIED`; stale timestamp => `NO_TRADE / MARKET_DATA_STALE_OR_MISSING`; recent caller timestamp => `REVIEW_ONLY / FRESHNESS_IS_NOT_AUTHENTICATED`.
- Every response labels the result `preview_only: true`, `orders_created: 0` and `live_execution: false`. A recent caller timestamp never authorizes an order.
- Regression tests assert all three decision states. Exact-head CI is required before this change is marked tested/verified.
- Boundary: return values and timestamps remain caller-supplied and unauthenticated; no exchange feed, corporate-action adjustment, holdings reconciliation or atomic paper-order reservation is implied.


## Dec 9 — correlation-estimator CI fixture correction

- Exact failing head: `6e22093db904d6a77add1701c12d0a0de31e0828`. Core Validation and Full Python Regression both failed only at `test_correlation_estimate_recent_timestamp_remains_review_only`: the test supplied five observations per symbol while the estimator contract requires at least 20. Core reported 914 passed / 1 failed; full regression reported 1,228 passed / 1 failed. Frontend build, Windows launcher parse, keyless RAG, Knowledge Substrate, Research Schema and Concept Bottleneck checks passed on that head.
- Corrected only the successful recent-timestamp test fixture to provide 20 aligned observations per symbol. The estimator's minimum-sample contract and production implementation were not weakened.
- Fix commit: `db9acf7f703746ed08b702f067c2751fc8025077`. Exact-head CI is pending; this correction is committed but not yet tested/verified by CI. Recheck both Core Validation and Full Python Regression before promoting status.
- This does not change the caller-supplied/unauthenticated nature of returns or timestamps, and does not add holdings integration or atomic paper-order risk reservation.

## Dec 10 — calendar-arbitrage fixture corrected for underlying identity

- Exact preceding head `1fd6ceb3f661b3c842e8268d0178692577e0ed9c` failed Core Validation and Full Python Regression on one regression fixture: the calendar-arbitrage test supplied two distinct contract IDs but omitted the now-required `underlying_id` on both legs. The ranker correctly failed closed; the test's expected review candidate was stale relative to the newer evidence contract.
- Updated only the test fixture to supply the same explicit `underlying_id: NIFTY` on both dated contracts. The production identity gate was not weakened.
- Test commit: `c155498975ec4b3733d39fbccd7ead83f04119c0`.
- Exact-head Actions lookup immediately after the commit returned no push/PR runs. Treat as committed, CI pending; do not inherit the preceding head's failures or the older green runs as verification of this fix.
- The evidence remains caller-supplied, not instrument-master authenticated. Distinct contract IDs and shared underlying identity do not establish deliverable equivalence, conversion factors, executable depth, costs, financing, settlement or fillability. No live orders.


### Dec 10 — quote-derived arbitrage ranking and CI regression triage

- The quote validator now computes gross spread from executable buy-at-ask / sell-at-bid legs, subtracts both supplied leg fees and conservative slippage, and carries the best depth-qualified positive net economics into the suitability result. Caller-declared generic edge/cost fields no longer inflate arbitrage ranking.
- The validator annotates a request-local copy only; caller input is not mutated.
- Regression covers a deliberately inflated caller edge and verifies reported gross edge (100 bps), fees (2 bps), net edge (98 bps), and input immutability for the fixture.
- CI triage on prior head 024da9a4 found one assertion mismatch: when depth was insufficient and net edge also non-positive, the validator returned the cost reason before checking size. Core and full regression each had one failure; 928 and 1,242 tests respectively passed. Frontend build, Windows launcher parse, RAG keyless and Knowledge Substrate passed; this was not a green head.
- The implementation now checks depth eligibility first and returns ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT when no direction has enough displayed size, before evaluating whether costs erase a depth-qualified spread. The new quote-derived economics test is added.
- Commits in this tranche: e280b136 (quote-derived economics), 13c2a9e (request-local copy), 979c186 (regression), fbb6b86 (trading-intelligence docs). The handoff matrix update is this follow-on documentation commit.
- Exact latest head CI must be checked after the branch update. No local test execution is claimed. Prior failed CI is explicitly recorded; no success inferred from earlier heads.
- Remaining execution limitations are unchanged: displayed depth can disappear; fee/slippage inputs are not authenticated; no depth-walk, market impact, borrow/funding, latency/queue/partial-fill, settlement or venue-permission model; no live orders.


### Dec 10 — arbitrage ranker now uses quote-derived economics (CI pending)

- Fixed the ordering defect where the ranker selected caller-declared expected edge/cost before the quote-evidence validator populated independently derived values.
- A valid arbitrage quote pair now supplies gross edge, combined per-leg fees plus slippage, and net edge to the rank. The caller's generic edge cannot inflate the result.
- Invalid/rejected quote evidence (including inadequate displayed depth) now reports zero gross/cost/net economics rather than echoing caller claims as if validated. The specific quote rejection reason is retained without a misleading generic edge rejection.
- Added a regression that supplies a deliberately inflated caller edge with insufficient displayed depth and asserts zero displayed economics plus `ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT`. Existing regression checks the 100/2/98 bps valid fixture and input immutability.
- Exact latest head after these changes: `e4b150f628215ebac81a98fb7e99cbfbdd8ea304`. GitHub Actions lookup returned no runs/status for this head at the time of handoff; committed, **not CI-verified**. No local test execution is claimed.
- Remaining limitations are unchanged: quote identity, timestamps, sizes, fees and slippage are caller-supplied/untrusted; displayed size can disappear; no authenticated feed, depth-walk/market-impact, funding/borrow, queue/latency, partial-fill, venue permission, settlement or tax model. This is not a fill simulator and never authorizes an order.


### Dec 10 — arbitrage suitability score uses validated net edge (CI in progress)

- Found a second-order ranking defect: the previous correction changed the reported arbitrage economics after quote validation, but the suitability score had already been calculated from the caller's unvalidated edge. That could still mis-rank a quote-validated candidate.
- Moved score calculation until after arbitrage quote validation. The score now uses the final validated net edge for arbitrage and the existing declared net edge for non-arbitrage strategies.
- Added a regression where the caller supplies a negative edge while synchronized, depth-qualified quote evidence implies 100 bps gross, 2 bps cost and 98 bps net. The expected heuristic score is 0.72 (0.20 trending fit + 0.24 confidence + 0.18 liquidity + 0.10 capped validated edge).
- Commits: `44d370f2e40222f9cf6f2e47d98b286d12a0ddea`, `9ee2ec8a4d24bd9ea42c6a53a007dd02aac06595`, `c83442cc482c96531310b1866b42962a661ad04e`.
- Previous exact head `0bc1862b27aab8ea50cae70feb25663b066062b4`: Core Validation and Full Python Regression failed; Knowledge Substrate, Research Schema, Concept Bottleneck, frontend build, Windows launcher parse and RAG-keyless jobs passed. The backend-keyless job and full-suite test step failed; their failure output still requires detailed triage. Do not call the previous head green.
- Current exact head `c83442cc482c96531310b1866b42962a661ad04e`: push Core Validation #2008 queued; Full Python Regression #1845 and Knowledge Substrate #1678 in progress at the latest lookup. No PR-event run returned yet. No pass is claimed for this head.
- Limitations: quote evidence remains caller-supplied and unauthenticated; no authenticated feed, depth-walk, partial fills, queue/latency, market impact, borrow/funding, venue permissions or live execution. Heuristic suitability scores are not calibrated probabilities.

### Dec 10 — depth eligibility must be evaluated per profitable arbitrage direction

- Exact-head CI for the prior scoring fix (c83442cc482c96531310b1866b42962a661ad04e) exposed two failures in Core Validation and Full Python Regression. Both had 930/1244 passing tests respectively; the only failures were the two insufficient-displayed-depth regressions.
- Root cause: the quote validator filtered directions by displayed size, but a deep reverse direction with a non-positive gross spread remained in the viable list. Its fees then produced ARBITRAGE_NET_EDGE_ERASED_BY_COSTS, masking that the only profitable direction lacked sufficient displayed depth.
- Corrected the eligibility predicate: a direction is depth-eligible only when its gross executable spread is positive and both legs meet desired quantity. If no such direction exists, return ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT; if a positive-gross direction is sufficiently deep but costs erase its net edge, retain ARBITRAGE_NET_EDGE_ERASED_BY_COSTS.
- Implementation commit: cc2df1fd1d91a72834edd17af0800b9b507e91a2. Existing regressions cover inadequate depth, rejected quote economics and fee-erased positive gross spread. Exact-head Actions lookup returned no run immediately after the write; this fix is committed, CI pending, and no local test execution is claimed.
- No evidence authentication or execution capability is added. Quotes/depth/fees/slippage remain caller-supplied; no depth-walk, market impact, partial fills, venue permission, borrow/funding, settlement or live order path.


## Dec 10 — arbitrage L1/L2 consistency gate

- Added a fail-closed check when both venues supply full order-book depth: each depth snapshot's best ask/bid must match that quote record's top-of-book ask/bid. Mismatch returns `ARBITRAGE_TOP_OF_BOOK_DEPTH_MISMATCH`; malformed/empty depth returns `ARBITRAGE_ORDER_BOOK_DEPTH_INVALID`.
- Added regression tests for a deliberately inconsistent snapshot (NO_TRADE, no caller-edge leakage) and a valid mapping-based snapshot.
- Source: `trading_intelligence/strategy_suitability.py`; tests: `tests/test_strategy_suitability.py`; rationale/limitations: `docs/TRADING_INTELLIGENCE.md`.
- Status: implemented and regression tests committed; exact-head CI has not yet returned for this new head. This is not source authentication and does not prove venue sequence identity, timestamp binding, fillability or executable arbitrage.


## Dec 10 — arbitrage consistency CI regression repair

- Exact head before repair: `7ae6cf289165fd102145ac12b8dd1f9c3b167c28`. Core Validation #2041 and Full Python Regression #1878 exposed four regressions introduced by the L1/L2 consistency gate: three legacy depth fixtures changed L2 without updating their L1 snapshot, and a no-cross top-of-book case was classified as insufficient size.
- Corrected the top-of-book classifier to return `ARBITRAGE_NO_EXECUTABLE_CROSS_SPREAD` when neither direction has positive gross spread. Kept size exhaustion distinct when a positive cross exists but available size is inadequate.
- Updated regression fixtures so deliberately changed L1 quote fields and their L2 best levels describe the same snapshot. The explicit mismatch test remains and still asserts fail-closed NO_TRADE with no edge leakage.
- Commits: implementation `08e55a0`; fixture corrections `2c596bb`. These commits are on `work/finai-completion-research`.
- CI at the time of repair: Core Validation failed (backend-keyless), frontend build passed, Windows launcher parse passed, RAG keyless passed. Full Python Regression: 1,265 passed, 4 failed (the four regressions above). Research Schema and Concept Bottleneck passed; Knowledge Substrate passed. The repair head has not yet returned push/PR workflow runs or combined statuses; **repair is committed but not CI-verified**.
- This is a screening consistency check, not feed authentication, depth-walk market impact, fill simulation or executable arbitrage. No live execution.


### Dec 10 — depth-gate CI regression repair

- Exact failed head: `4dae932fdd3697a12afdeb2479e57e0911f26da4`. Core Validation backend-keyless failed 3 arbitrage assertions (952 passed); Full Python Regression failed the same 3 assertions (1,266 passed). RAG, frontend build, Windows launcher parse, Knowledge Substrate, Research Schema and Concept Bottleneck jobs passed.
- Root causes: top-of-book no-cross classification was evaluated after the partial-depth gate; two tests also changed L2 levels without updating the corresponding L1 quote fields.
- Fix: test for a positive cross at L1 before checking depth completeness, so no-cross and insufficient-depth outcomes remain distinct. Updated the multi-level and insufficient-depth fixtures to keep L1/L2 best prices consistent. The explicit mixed-snapshot rejection regression remains intact.
- Commits: `653253ed799f7cb43697f471c35eb5ad0a3ce98d` (classification) and `021e387a76548129fd8bc6dc22c9c981d2d45a80` (fixture consistency).
- The new exact head has been pushed; exact-head CI must complete before this repair is marked verified. No local test execution is claimed. Quotes/depth remain caller-supplied and unauthenticated; no live feed or execution claim.


### Dec 10 — arbitrage depth insufficiency classification repair

- Exact failing head: `42fb3ea2263c4cb163deb0ddca036d7546b1be99` (Core Validation run 48480586243; Full Python Regression run 48480586290).
- Both suites exposed the same single regression: when neither direction could fill the requested quantity from supplied multi-level depth, the ranker reported `ARBITRAGE_NET_EDGE_ERASED_BY_COSTS` instead of `ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT`. The no-fallback safety decision was still NO_TRADE, but the reason code was semantically wrong.
- Fix: `e787795c6ec6a8073a181a6e5476a37a3575f43e` now checks whether at least one direction is fully depth-complete before evaluating net edge. If neither direction is complete, it returns the insufficient-size reason; if a complete direction exists but fees/slippage erase its edge, the cost-erased reason remains.
- Exact failing-run evidence: Core backend-keyless 1 failed / 954 passed; Full Python Regression 1 failed / 1,268 passed. Frontend build, RAG keyless, Windows launcher parse and Knowledge Substrate passed. The only reported failure was `tests/test_strategy_suitability.py::test_arbitrage_depth_incomplete_does_not_fall_back_to_top_of_book`.
- The fix commit has been pushed to the PR branch. At the first post-push lookup, no push or pull_request workflow runs had yet appeared for the new SHA. It is **committed, not CI-verified** until exact-head Core and Full Regression pass.
- Scope boundary remains: caller-supplied unauthenticated quote/depth snapshots; no queue priority, cancellation, actual fills, borrow/funding, venue-specific contract master or live execution. No live orders, provider credentials or paid resources.


### Dec 10 — statistical-arbitrage research gate

The strategy registry now distinguishes the general `pairs` style from `statistical_arbitrage`. The latter requires three explicit candidate attestations before it can become `SUITABLE_FOR_REVIEW`: pair diagnostics valid, calibration/holdout samples separated, and survivorship review completed. Missing any one returns `NO_TRADE` with a specific reason. This is a conservative integration contract, not a claim that the upstream assertions are independently authenticated; a future API workflow must bind these flags to the frozen pairs research manifest and validation report. The ordinary pairs research path remains unchanged.

Code/test commits: `aec80e67b3e73f9ea011dda0d1e5f38ad68f25cf`, `c3cf6a11ed15a02d9c8a48a32490f4bb6f24ce61`. Exact-head CI is pending; no pass is claimed.

### Dec 10 — exact-head arbitrage depth regression repair

- Statistical-arbitrage suitability gate commits: `aec80e67b3e73f9ea011dda0d1e5f38ad68f25cf` and `c3cf6a11ed15a02d9c8a48a32490f4bb6f24ce61`.
- Exact head `f4f5befe2ab36f328eb576e9a726c7e67f3a365f` failed Core Validation run [48496965152](https://github.com/unknown-100105/FinAI/actions/runs/48496965152) and Full Python Regression run [48496965112](https://github.com/unknown-100105/FinAI/actions/runs/48496965112). Both identified the same arbitrage reason-code regression: a fully sized but non-positive reverse route was counted as a completed route, masking the positive but undersized route. Counts: Core 958 passed / 1 failed; full suite 1,272 passed / 1 failed. Frontend build, Windows launcher parse, RAG keyless and Knowledge Substrate passed.
- Repair commit `ff0d4f9ee39af8667c991ec10f6b73f7deeac581` now considers a route depth-complete for this gate only when the requested quantity is fillable **and** its depth-walk gross edge is positive. This preserves the distinction between insufficient executable size and a genuinely executable positive spread whose costs erase net edge.
- The repair is committed; exact-head CI is pending. No local execution is claimed. The quote/depth data remain caller-supplied and unauthenticated; no live execution or fill guarantee.


### Dec 10 — realized trade attribution primitive

- Added trading_intelligence.attribution.summarize_trade_attribution for closed-trade grouping by symbol, strategy or side.
- It reconciles gross P&L, recorded costs and net P&L, rejects non-finite/boolean/malformed records and missing group labels, and reports win/loss counts, win rate and net contribution. Zero aggregate net P&L yields undefined (null) contribution percentages rather than division artifacts.
- Added focused regression tests for reconciliation, grouping, zero-net behavior and invalid records.
- Status: implemented as a reusable deterministic domain primitive and covered by tests in source; not yet API/UI/paper-journal integrated, and not independently executed in this connector run. No causal attribution or strategy-skill claim.


### Dec 10 — quote-depth impact classification correction

The full-suite run on prior head `ea8d8d24686d82c2c6302622a932ed7f876325e5` exposed one stale expectation in `test_arbitrage_depth_costs_can_erase_apparent_top_of_book_cross`. The supplied books could fill the requested quantity, but the depth-walk VWAP made the gross edge non-positive before fees. This is neither insufficient size nor fees erasing a still-positive depth-adjusted edge.

The validator now returns `ARBITRAGE_DEPTH_IMPACT_ERASES_GROSS_EDGE` for that case; it preserves `ARBITRAGE_EXECUTABLE_SIZE_INSUFFICIENT` when neither route can fill, and `ARBITRAGE_NET_EDGE_ERASED_BY_COSTS` when a complete depth-adjusted positive gross edge is erased by fees/slippage. The regression assertion was updated to match the economics. This remains a screening result over caller-supplied unauthenticated snapshots, not a fill simulation or live execution path. Exact-head CI is required before this correction is marked verified.


### Dec 10 — backtest realized-attribution API integration

- `POST /api/v1/trading-intelligence/backtest` now returns `realized_attribution` grouped by symbol, strategy and direction using the deterministic attribution primitive.
- Backtest trade `gross_pnl` is based on slippage-adjusted fills while `trade_costs` records fees plus slippage. The API reconstructs pre-cost gross as net P&L plus recorded execution costs and labels that basis explicitly; no engine metrics or fills are changed.
- Added a focused endpoint regression using deterministic fixture output. The persistent paper journal already has its own richer order-linked attribution; this new response integrates the primitive into the reproducible OHLC backtest path rather than duplicating journal storage.
- Code/test/docs commits: `f3b66be`, `bcd7a4d`, `87d573f`. Exact-head CI must complete before this is marked tested/verified. No local execution, live feeds or broker integration are claimed.


### Dec 10 CI repair follow-up — portfolio attribution and arbitrage depth

- Investigated exact-head PR CI for `8b8435ec5754fd2e653f3d8af6cbb53c65e89efd`. Core Validation and Full Python Regression failed; frontend build, Windows launcher parse, RAG keyless, Knowledge Substrate, Research Schema and Concept Bottleneck passed.
- Full-suite failure details: the attribution API test double omitted the `strategy` attribute used by the endpoint; portfolio attribution and portfolio metrics differed by ₹0.02 because closed-trade values are rounded individually while portfolio equity accumulates unrounded fills. The test now supplies a complete payload stub and explicitly permits a two-paisa aggregate rounding tolerance. This is a test-contract adjustment, not a change to portfolio accounting.
- Core/full-suite arbitrage assertions exposed an order-book classification edge case: a fully fillable but negative reverse route could mask an under-sized positive L1 route. The validator now considers completeness only for directions with a positive top-of-book cross before classifying depth insufficiency versus depth-impact-erased edge.
- Commits: `e4eb5e4` (positive-route depth classification), `4e4523d` (API test payload), `b778058` (portfolio rounding assertion).
- Exact current head: `b77805810808778c472e7f97471ae591fa2172e2`. The GitHub Actions lookup has not yet returned push/PR runs for this head; **these repairs are committed but not CI-verified**. Do not infer success from the preceding head.
- Scope boundary: the two-paisa assertion documents current per-trade rounding behavior; it does not force the attribution response to reconcile exactly to the equity-curve total. A future accounting improvement should reconcile at a shared precision/source-of-truth rather than silently allocating a rounding residual.

## Dec 10 — model and technology explorer UI

- Added a **Models & technology** workspace to the React navigation.
- The UI consumes the existing task-aware model-selection API and the full 32-category taxonomy API; it does not duplicate the registry or claim all catalog families are installed.
- Shows the four model-selection profiles, all registered model-selection tasks, chosen engine/family, rationale, validation requirements, alternatives, server-side safety boundary, and hardware/deployment policy.
- Shows CPU/RAM/VRAM/latency as “Not measured” when the backend reports null. No benchmark numbers are fabricated.
- Shows the unresolved `stair`, `STAI` and `EPO` terms as returned by the taxonomy API.
- This is a rationale/visibility UI only. Alternative choices are not an execution override and cannot bypass deterministic risk/policy checks. Provider health remains server-owned; no model weights are downloaded to the client.
- Code commits: `d062efdb` (typed API client), `23ba6504` (explorer component), `92ffde4e` (component styles), `a4c48b32` (navigation integration).
- Documentation commit: `391f9ea708461d4a929c703283ac38103cb921f2`.
- **Verification:** exact-head frontend build and required backend/frontend CI checks are pending. Browser/Windows target-runtime verification is not claimed.

## Dec 10 — reusable Agent Skills library

**Implementation:** added six project-specific, portable Agent Skills under .github/skills/:
- quantitative-research — falsifiable strategy and statistical research, baselines, multiple-testing and robustness.
- backtesting-risk — time-aware backtests, execution assumptions, portfolio risk, paper controls and evidence classification.
- financial-ai-ml — deterministic-first model selection, AI/ML evaluation, RAG and provider safety.
- market-data-engineering — typed feed schemas, provenance, freshness, instrument metadata and multi-venue quote validation.
- production-engineering — established language/technology strategy, API contracts, SQLite transactions, Windows setup, security and reliability.
- github-workflow — branch/PR constraints, exact-head CI checks and factual handoffs.

**Quality gate:** added scripts/validate_agent_skills.py and .github/workflows/validate-agent-skills.yml. The validator checks required frontmatter, valid and directory-matching skill names, uniqueness, non-empty descriptions/bodies and a 500-line limit. The workflow triggers on changes to the skill tree, validator or workflow.

**Documentation:** added docs/AI_AGENT_SKILLS.md and linked the library from the README and AI/model technology matrix.

**Important scope boundary:** these are reusable instructions, not model fine-tuning, automatic tool installation, added permissions, provider configuration or implementation of the capabilities described. A skill-compatible agent still needs workspace discovery enabled; this repository uses .github/skills/ as the canonical source. Native Codex CLI installations that do not use VS Code's experimental workspace discovery may need an explicit local skill-path/copy setup.

**Verification:** committed; exact-head CI and local target-agent discovery remain to be checked. Do not describe the skills as validated by CI until the new exact-head workflow succeeds. No live trading, paid services, credentials, main-branch changes or PR merge.

### Dec 10 — shared-cash backtest attribution integration

The shared-cash multi-instrument research endpoint now exposes the common realized attribution contract by symbol, strategy and side, using the closed trades already emitted by the simulator. Added an API regression covering all groupings and gross-basis labeling. Trade rows are rounded to currency precision while the cash ledger accumulates full precision; grouped trade attribution can therefore differ slightly from authoritative portfolio net P&L. This is disclosed and tested with a two-paisa tolerance rather than silently rewriting ledger values. No live execution or paper-ledger mutation is involved.


### Dec 10 — options suitability collateral/coverage evidence

- Added fail-closed portfolio-evidence gates for short calls/covered calls and short puts/cash-secured puts; protective puts and collars also require underlying-coverage evidence before human review.
- Added six negative and six positive suitability regressions. Passing evidence still means review-only, never order authorization.
- Exact code/test/docs commits: `83d7f594`, `db585036`, `df01040a`.
- Limitation: evidence fields are upstream attestations. No authenticated broker holdings, cash, buying-power, margin, assignment or settlement integration is claimed. Server-side portfolio binding remains required.
- Exact-head CI for `df01040ac2a114827320c4d6736122e79952a66c` is pending lookup; this tranche is committed, not yet CI-verified.


### Dec 11 — factor-shock scenario API integration

- Exposed the existing deterministic factor sensitivity engine at `POST /api/v1/trading-intelligence/scenarios/factor-shocks` through strict Pydantic request models; unknown fields and malformed factor/scenario inputs fail with 422.
- Added API/domain regressions for signed hedge netting, endpoint output/limitations and invalid factor/extra-field rejection.
- This endpoint is keyless and uses only caller-supplied signed market values, betas and shocks. It is explicitly `SCENARIO_RESEARCH_ONLY`; it is not VaR, a forecast, calibrated causal inference, options convexity/Greeks or a trade signal.
- Exact implementation commits: `c807bea7698eb2bbf8c4513ba28b9c9ce3f0b5f5` (router), `a8827e4b5b721a151a0b9c0c228e2e4aacb9d808` (application wiring), `4b6b008937dc0165f222783c5c57ea8f438f9386` (tests).
- CI for this API integration is pending; no local repository test execution is claimed. Do not mark tested/verified until exact-head Core and Full Regression workflows pass.


### Dec 11 — realized attribution diagnostics

- Extended deterministic closed-trade attribution with portfolio/group expectancy per trade, average net winner/loser and gross profit factor.
- Zero gross-loss denominator is explicitly labelled `UNDEFINED_NO_GROSS_LOSSES`; absent win/loss averages are null.
- Added regression coverage for mixed outcomes and no-loss denominator behavior; methodology and limitations documented in `docs/TRADING_INTELLIGENCE.md`.
- Status: implemented and regression tests authored; exact-head CI is pending. This is descriptive realized-trade analysis only, not causal attribution, forecasting or evidence of strategy skill.


## Dec 11 — expanded realized attribution distribution diagnostics

- Added median net P&L and average recorded cost per closed trade to the deterministic attribution primitive, both overall and grouped by symbol/strategy/side.
- Empty trade samples return null for both metrics; the median is explicitly descriptive and does not replace tail-risk analysis.
- Added regressions for mixed samples, grouped calculations and empty samples.
- Commits: `09c1b37` (metrics), `3d16eb0` (typing), `3bf953d` (tests), `3c15f1e` (methodology docs), plus this matrix reconciliation.
- Exact-head Actions lookup for `3c15f1eaef20f22531c3e724a712c6e09e14119a` returned no push or pull_request workflow runs at the time of inspection. This tranche is **committed, not CI-verified**; no local test execution is claimed.
- The metrics use already-recorded trade costs and closed-trade P&L; they do not independently model fees, taxes, funding, open positions, data provenance or causality.


## Dec 11 — portfolio-level net profit factor

- Added top-level `gross_profit_factor` and `net_profit_factor` to realized trade attribution, matching the already available per-group metrics. The net value uses positive net P&L divided by absolute negative net P&L after each trade's recorded costs; gross remains a separately labeled pre-cost diagnostic.
- Undefined semantics are explicit: all-flat/no-win samples return null; positive-only samples return `UNDEFINED_NO_NET_LOSSES` (and the analogous gross status). This avoids presenting infinity or silently treating a no-loss sample as a finite ratio.
- Regression tests cover portfolio aggregation and the no-loss/flat cases using deterministic fixtures.
- Commits: implementation `d4a67aaa2f16d480d5b8b3d7a70da63ed58305f8`; tests `a66bc3db42f3108bacc8bc7504f268fa9c6450e2`.
- Exact-head CI was not yet returned at the time of this note. Do not mark this tranche CI-verified until push and PR workflows for the exact head complete. No local test execution is claimed.
- Limitation: attribution is descriptive closed-trade accounting, not causal alpha attribution; completeness and authenticity of fees, taxes, funding and source trades remain upstream responsibilities.


## Dec 11 — portfolio profit-factor CI regression repair

- The first full-suite run for the attribution tranche exposed a precision mismatch: the portfolio net profit factor was rounded to four decimal places while the test compared the unrounded ratio with a tighter tolerance. The implementation also contained a duplicate `gross_profit_factor` dictionary key, which obscured the earlier aggregate calculation.
- Fixed `trading_intelligence/attribution.py` to emit portfolio gross and net profit factors at eight decimal places and removed the duplicate gross-factor key. This preserves useful precision for downstream reporting and ensures each metric is derived once from the already validated aggregate totals.
- Fix commit: `e8886f5a12c474e48b88a7eff7ef5ed09c86aba5`.
- The failing parent full-regression run executed 1,334 tests: 1,333 passed and one failed solely on the four-decimal precision assertion. Core Validation and Knowledge Substrate passed on the parent; Research Schema, Concept Bottleneck and Agent Skills passed on the matching PR event. The fix head has been pushed to the PR branch; exact-head Actions had not yet appeared at the time this note was prepared. Do not mark the fix CI-verified until the new full regression and Core Validation runs pass.
- No live execution, paid services, credentials or Windows runtime testing are involved in this correction.
## Dec 11 — grouped performance-attribution precision

- The portfolio-level profit-factor regression exposed four-decimal truncation (4.2857 instead of approximately 4.2857142857). The aggregate gross/net ratios now retain eight decimal places.
- This follow-up applies the same eight-decimal precision to per-group gross and net profit factors, avoiding inconsistent precision between portfolio totals and symbol/strategy/side breakdowns.
- Added a regression using non-terminating gross profit factor (10/3) and a separate net profit factor (9/4).
- Implementation commits: `e8886f5a12c474e48b88a7eff7ef5ed09c86aba5`, `ca787e546cdadf493e424a8fa65b5657067d1c98`; test commit: `8b93876520e32cc4fafc51472601b79509ed44b1`.
- This is descriptive realized-trade arithmetic only. It does not add open-position/unrealized attribution, causal attribution, or evidence of strategy skill. Exact-head CI must pass before this tranche is marked tested/verified.

## Dec 11 — breakeven-aware realized attribution

- Added portfolio- and group-level breakeven_trades and breakeven_rate_percent to deterministic closed-trade attribution. Exactly-zero net P&L is reported separately and is not counted as a win or loss; empty samples return count zero and a null rate.
- Added regression coverage for mixed win/loss/breakeven samples, grouped counts/rates and empty-sample behavior.
- Updated the attribution contract documentation. This remains descriptive closed-trade analysis; it does not infer causality, include open positions, or prove strategy skill.
- Commits: implementation 888a1bf69132dac12036410fae51d9e4f45c83ba, tests e2b8e01f7e1677e70995419cae1598c4b576f9a3, docs 712a652fb1955bee6ceebfc56460c7dc276a48e5.
- Exact-head CI is pending for the new head; do not mark this tranche tested/verified until required push and PR workflows complete. No local test run is claimed.


## Dec 11 — breakeven attribution precision CI repair

- Exact head `6b894b992c9798ead565ce654a5aaef32e350d9d` passed Core Validation and Knowledge Substrate on push and PR events, but Full Python Regression failed one new assertion: the breakeven percentage was rounded to four decimal places (`33.3333`) while the test expected the more precise one-third percentage. The remaining 1,336 tests passed.
- Corrected portfolio and grouped breakeven percentages to retain eight decimal places, matching the precision policy already used for profit factors. No classification or P&L arithmetic changed.
- Fix commit: `0740da00bf2e10b644bef0b6934e6ba9eb8ae38d`; contract-doc commit: `f935e91b664f588d7bd366ecd07abc78b088967a`.
- New exact-head CI must complete before this tranche is marked verified. No local test execution is claimed.


## Dec 11 — exact-head CI verification for breakeven attribution precision

- Current branch/PR head: `5ece10a49969fafafafdc0e8cfaf22dc0c9c2104`.
- The code correction at `0740da00bf2e10b644bef0b6934e6ba9eb8ae38d` retains eight decimal places for portfolio and grouped breakeven rates. The follow-on contract docs and this matrix update are documentation-only.
- Exact-head push workflows passed: Core Validation [#48713757962](https://github.com/unknown-100105/FinAI/actions/runs/48713757962), Full Python Regression [#48713757964](https://github.com/unknown-100105/FinAI/actions/runs/48713757964), Knowledge Substrate [#48713757998](https://github.com/unknown-100105/FinAI/actions/runs/48713757998).
- Exact-head pull_request workflows passed: Core Validation [#48713764273](https://github.com/unknown-100105/FinAI/actions/runs/48713764273), Full Python Regression [#48713764271](https://github.com/unknown-100105/FinAI/actions/runs/48713764271), Knowledge Substrate [#48713764288](https://github.com/unknown-100105/FinAI/actions/runs/48713764288), Research Schema [#48713764294](https://github.com/unknown-100105/FinAI/actions/runs/48713764294), Concept Bottleneck [#48713764264](https://github.com/unknown-100105/FinAI/actions/runs/48713764264), and Agent Skills Validation [#48713764323](https://github.com/unknown-100105/FinAI/actions/runs/48713764323).
- This confirms the breakeven precision correction and the repository's configured CI contracts on this exact head. It is not a Windows laptop runtime test, live-feed/provider test, or production-readiness certification.
- No local test execution is claimed. PR #27 remains draft/open/unmerged; `main` is untouched.


## Dec 11 implementation — candidate-caused volatility breach attribution

- Correlation-aware portfolio preview now reports whether the existing book already breached its volatility ceiling before a candidate was added.
- Added `existing_portfolio_limit_breached_before_candidate`, `candidate_caused_volatility_limit_breach`, and a signed percentage change in portfolio volatility relative to the baseline. The percentage is null for a zero-volatility baseline.
- Overall NO_TRADE behavior is unchanged whenever the combined portfolio exceeds the configured ceiling. This is explanatory attribution, not order authorization.
- Added API regressions for a candidate that causes the breach, a pre-existing breach that must not be blamed on the candidate, and the zero-risk baseline percentage boundary.
- Updated `docs/CORRELATION_AWARE_RISK_PREVIEW.md`.
- Code commit: `8fc9173a92c51653c5a069d0c0907ab015eb8d40`; regression commit: `526abf750c1ae588d06b88e7dd0d0cfd33691eff`; documentation commit: `58ad15311e2cb560a7923c2ec3ff2a1ff8d90579`.
- Exact-head CI is pending; do not mark this tranche tested/verified until the new Core Validation and Full Python Regression runs pass.
- Limitations remain: weights, volatilities and correlations are supplied by the caller, not authenticated; this preview is not integrated with atomic paper-order reservation and does not model nonlinear derivative exposures, liquidity, margin, fees or stress/regime changes.


## Dec 11 — realized closed-trade path diagnostics

- Added cumulative realized-P&L path drawdown, maximum consecutive net-loss count, ending cumulative realized P&L and explicit input-sequence ordering to trade attribution.
- The calculation is deterministic and uses the supplied closed-trade order; it starts at zero cumulative P&L and is **not** account-equity/portfolio-NAV drawdown. Chronological interpretation requires callers to supply chronologically ordered trades.
- Added regression coverage for drawdown/loss-streak arithmetic, empty samples and non-loss samples.
- This remains descriptive realized-trade accounting. Open positions, cash flows, financing and missing costs are excluded; no portfolio risk-limit or strategy-skill claim is made.
- Status: implementation and regression tests committed; exact-head CI pending until Actions reports on the new branch head.
