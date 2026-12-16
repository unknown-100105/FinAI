# FinAI v1 Completion Audit (Initial Remote Inspection)

**Audit date:** 2026-11-28  
**Repository:** `unknown-100105/FinAI`  
**Branch inspected:** `main`  
**Working branch:** `work/finai-completion-research`  
**Scope:** Remote inspection only. This is not a local test run.

## Evidence and limits

Repository metadata and top-level directories were inspected through GitHub. The connector can read and edit repository files and create branches, but it does not provide a local checkout or execution environment for running the project's Python, frontend, or integration tests. Accordingly, no test result in this document is marked passed based on remote inspection alone.

## Known top-level subsystems

- `app/`, `frontend/`: application and UI
- `finai/`: application pipeline, router, RAG, tools, safety, model, tests
- `router/`: TF-IDF router and router gate
- `rag/`: hybrid retrieval
- `orchestrator/`: execution and dispatch
- `finance_engine/`: EMI, interest, SIP, parsing, engine
- `policy/`: authority, rules, validation
- `portfolio/`: portfolio capabilities
- `xai/`: explainability
- `benchmarks/`, `evaluation/`: evaluation and benchmark assets
- `llm/`: provider and model integration

## Status matrix (must be refreshed with execution evidence)

| Area | Remote inspection | Execution status | Required evidence |
|---|---|---|---|
| Branch integrity and recovery | Working branch created | Not verified | Branch/commit comparison; clean checkout |
| Python test suite | Tests exist | Not run here | CI test run, report and failing tests |
| Frontend build/lint | Frontend exists | Not run here | CI build/lint logs |
| API and integration | Test files exist | Not run here | API smoke and end-to-end CI |
| Intent router | TF-IDF router/gate exist | Not run here | confusion matrix, rejection/clarification metrics |
| RAG | Hybrid FTS5/FAISS/RRF implementation exists | Not run here | recall/precision, evidence attribution, freshness |
| Finance engine | Deterministic services exist | Not run here | formula/reference tests, boundary tests |
| Policy/authority | Policy modules exist | Not run here | access-control and policy contract tests |
| Causal/risk capabilities | Prior reports describe prototypes | Not verified against current main | architecture/training status and benchmark |
| XAI | XAI directories/tests exist | Not run here | end-to-end claim/provenance audit |
| Paper trading | Prior reports mention subsystem | Not verified | restart, persistence, reconciliation, kill-switch tests |
| Provider integrations | Provider modules exist | live tests blocked without credentials | keyless tests plus credentialed smoke tests when available |
| Security | No full current audit yet | Not run | threat model, auth, injection, secrets, rate-limit, isolation checks |
| Deployment/operations | No full current audit yet | Not run | deployment checklist, observability, rollback, recovery drill |

## Release gate

FinAI must not be labeled production-ready until each applicable row has evidence attached to the release candidate. Missing API keys may block live provider validation but must not block keyless tests, mock integration tests, documentation, and local offline flows.

## Next audit actions

1. Get a local checkout or a CI workflow with the project's supported runtime.
2. Run the canonical backend test command and capture failures.
3. Run frontend build/lint and browser smoke checks.
4. Run existing verification scripts and benchmark commands.
5. Fix failures in small commits; do not rewrite unrelated code.
6. Re-run the complete suite on the exact release candidate.
7. Refresh this matrix with report paths, workflow links, commit SHA, and actual status.


## Dec 2 addendum — Keyless Trading Intelligence screen

Implemented on the completion branch (see draft PR #27):
- Keyless API under /api/v1/trading-intelligence: status, strategy catalog and candle analysis.
- Technical screens for EMA trend, 20-bar momentum, mean-reversion z-score and breakout; EMA20/50, RSI14, ATR14, realized-volatility and regime diagnostics.
- OHLC, timestamp timezone/order/freshness and history-length checks; signal-conflict and round-trip-cost screens that can abstain with NO_TRADE.
- Illustrative ATR-based stop/target and risk-budget sizing, constrained by position notional. Zero-sized positions are blocked.
- Options and futures are blocked from position-sizing recommendations without contract metadata; provider/research-dependent strategy families are explicitly catalogued.
- React workspace for supplied candle JSON and clearly labeled synthetic demo; no real feed or order execution.

Exact-head CI:
- Core backend/keyless **324 passed**, hybrid RAG, frontend build and Windows launcher parse passed on code head 9260c54d.
- Research Schema, Concept Bottleneck and Knowledge Substrate workflows passed on 9260c54d.
- Full Python regression was still running on 9260c54d; follow-up commits have triggered fresh CI. Do not treat newer heads as verified until their own checks complete.

Boundaries: strategy scores are heuristics, not calibrated probabilities; the movement proxy is not expected return. Options Greeks/payoffs, futures contract sizing, paired/live arbitrage, event/news feeds, scalping execution, live data providers and brokerage are not implemented. The user has not performed Windows runtime testing.



## Dec 2 addendum — Persistent paper-account concentration and model-scope record

Implementation on `work/finai-completion-research`, exact verified head
`8dec6e1f7940094bfd21f5a9924cc9d9f24bb1a9` (before this documentation-only addendum):

- SQLite-persisted sector/issuer classifications and exposure caps, enforced on projected BUY exposure; SELLs remain available.
- API endpoints for cap configuration and instrument classification; frontend controls and order metadata inputs.
- Paper backup schema v3 preserves classification and cap settings; schema v1/v2 remain importable.
- Exact-head Core Validation, frontend build, backend-keyless, RAG-keyless, Windows launcher parse, research schema, concept benchmark, provenance benchmark and full Python regression workflows all completed successfully. See PR #27 checks and [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46826922491).

Scope clarification: repository research context resolves the user's typed “stair” to **STAIR — Structure Aware Information Retriever**. The isolated package includes a validated ToC schema and a tiny keyless lexical ablation; paper-faithful model training/decoding and SearchTome reproduction remain deferred. A separate “STAI” acronym is not established. “EPO” remains undefined and is not treated as a proprietary instrument; equities, IPO/new listings and options stay separate categories.

The 32-category model reference and decision status are recorded in `docs/AI_MODEL_TECHNOLOGY_MATRIX.md`. Python/FastAPI, React/TypeScript and SQLite are current choices. Rust is explicitly deferred until a measured performance or safety boundary justifies the FFI/build cost. Hosted inference remains optional and no platform-operated free inference capacity is provisioned. The ₹0 path uses deterministic engines, fixtures, local SQLite and keyless retrieval; live data and hosted inference cannot be promised lifetime-free.

Outstanding: Windows runtime smoke test by the user; live market-data/provider verification; managed multi-provider inference health/failover and cost/privacy operations; authoritative sector/issuer classification; strategy model benchmarks and calibration; options/futures accounting; tax, borrow, funding, corporate-action and market-impact models; persistent paper-account mark scheduling; brokerage execution safeguards (still disabled); and full cross-feature completion/verification. Do not label the application production-ready from CI alone.


## Dec 2 current status snapshot — supersedes the initial audit matrix

The initial table above was a pre-execution checklist. The following is the current evidence-based snapshot on implementation head 3042dd927a054d3225119a732b66ee6fb4ecd845 (the next commit may change the branch SHA):

| Area | Implemented | Tested / CI evidence | Integrated | External verification still outstanding |
|---|---|---|---|---|
| Branch / PR integrity | Dedicated completion branch; PR #27 targets main | GitHub branch and PR metadata inspected | Draft PR updated; issue #26 updated | Review/merge intentionally not performed |
| Python regression | Backend, research and deterministic subsystems | 657 passed, 3 warnings on exact head | Core modules and API tests | Dependency deprecations remain |
| Frontend | React/TypeScript workspaces incl. Trading Intelligence and Options Lab | Production build passed | Options Lab linked in navigation and overview | Browser interaction and Windows runtime smoke |
| Technical strategy screen | Trend, momentum, mean-reversion, breakout; NO_TRADE data/cost/risk gates | Core backend tests passed | /api/v1/trading-intelligence/analyze | Calibrated confidence, multi-timeframe confirmation and live feeds |
| OHLC backtesting | Four strategy rules, next-open fills, costs/slippage, ATR risk, walk-forward and shared-cash multi-asset research | Full regression and Core Validation passed | Single, walk-forward, sensitivity and portfolio APIs/UI | Survivorship/point-in-time universe, market impact, borrow, taxes, corporate actions and independent validation |
| Options | European BSM, same-expiry payoff and limited two-expiry calendar/diagonal nearest-expiry mark-to-model | Reference-value, parity, Greek-sign, payoff and API tests; new per-leg expiry cases added | /options/analyze, strategy catalog and React Options Lab | American exercise, IV-surface evolution/skew, exchange lot rules, margin, assignment, taxes and settlement |
| Paper trading | SQLite ledger, backup/restore, risk and concentration guards | Restore, ledger, drawdown and exposure tests pass | UI and API | Scheduled/live marks and broker integration; live execution stays disabled |
| RAG / provenance | FTS5, optional FAISS, RRF, query-time evidence identity and freshness metadata | Keyless RAG and provenance workflows passed | Chat and Knowledge Search | External source authenticity and broader corpus recall |
| STAIR / “stair” | Resolved as STAIR — Structure Aware Information Retriever; schema and small lexical context ablation | Isolated schema/retrieval tests and tiny fixture benchmark pass | Research namespace only | Paper-faithful training/decoding and SearchTome reproduction |
| Causal / systemic risk | Feature-flagged user-DAG and cyclic sensitivity research prototypes | Research tests/benchmarks pass | Opt-in research APIs | No discovered/calibrated causal graph or validated systemic-risk model |
| Model / technology decisions | 32-category reference catalog and selection rationale in docs/AI_MODEL_TECHNOLOGY_MATRIX.md | Decision records and fixture tests where applicable | Python, TypeScript, SQLite; optional model paths | Strategy model calibration/benchmarks and managed provider operations |
| Security / operations | Input validation, body limits, rate limiting, local-only data boundaries | Contract tests pass | Core APIs | Full threat-model/security review, auth/isolation, monitoring/recovery drill |
| Live providers / deployment | Optional provider boundaries and keyless fallbacks | Mock/keyless CI only | No provider key required for core | Real feeds, hosted inference capacity, brokerage credentials and Windows runtime remain unverified |

### Options tranche — Dec 2

A dedicated Options Lab now supersedes the earlier statement that no options payoff/Greeks work exists. It uses user-input European Black-Scholes-Merton assumptions for same-expiry strategies and a limited two-expiry calendar/diagonal nearest-expiry mark-to-model scenario. The general OHLC signal scanner still returns NO_TRADE for OPTIONS because its technical indicators do not replace contract analytics. American exercise, IV-surface evolution, margin, assignment and settlement remain outstanding.

Exact-head CI:
- Full Python Regression: https://github.com/unknown-100105/FinAI/actions/runs/46833685084 — 657 passed, 3 warnings.
- Core Validation: https://github.com/unknown-100105/FinAI/actions/runs/46833685037 — backend 436 passed; RAG, frontend production build and Windows launcher parsing passed.
- Research Schema: https://github.com/unknown-100105/FinAI/actions/runs/46833685141 — passed.
- Concept Bottleneck: https://github.com/unknown-100105/FinAI/actions/runs/46833685132 — passed.
- Knowledge Substrate: https://github.com/unknown-100105/FinAI/actions/runs/46833685018 — passed.

The warnings are dependency deprecations. CI does not establish Windows runtime, live market-data, brokerage, hosted inference or production readiness.


## Dec 2 addendum — Multi-market strategy and instrument registry

Implementation commit: `48056d585d2182cf9d2c0dd92c688b3ffff91a01`.

- Added `GET /api/v1/trading-intelligence/catalog` as a keyless, static capability registry. Eight market families distinguish directly tradable instruments from index benchmarks and enumerate metadata prerequisites.
- Registered long-term, position, swing, intraday, scalping, trend, momentum, mean-reversion, breakout, pairs/statistical arbitrage, cross-exchange, calendar/basis/funding, market-neutral, hedging, event-driven, IPO/new-listing, multi-leg options including limited European calendar/diagonal scenarios.
- Registry status values separate implemented rules, limited implementations, research-only candidates, provider-dependent capabilities and deferred features. Strategy/style/market references and risk disclosures are contract-tested.
- Trading Intelligence UI now supports market and style filters and shows prerequisites, horizons and risk disclosures.
- EPO remains undefined; it is not treated as a proprietary instrument. Equities, IPO/new listings and options remain separate categories.

### Verification on implementation head

- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46843355952): 658 passed, 3 warnings, 9.82 s.
- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46843355825): backend 437 passed, 2 warnings; RAG 40 passed; frontend production build and Windows launcher parse passed.
- [Research Schema](https://github.com/unknown-100105/FinAI/actions/runs/46843356024), [Concept Bottleneck](https://github.com/unknown-100105/FinAI/actions/runs/46843355821), and [Knowledge Substrate/Provenance](https://github.com/unknown-100105/FinAI/actions/runs/46843356131): passed.

### Remaining boundaries

The registry is metadata, not an active feed or signal for every listed strategy. Cross-exchange/basis arbitrage and event/IPO analysis need validated providers; scalping remains research-only; futures require contract multiplier, margin, expiry and settlement models; calendar/diagonal options remain limited by constant per-leg IV and European-only assumptions; full volatility-surface and exercise/settlement semantics remain outstanding. Live brokerage remains disabled. Windows runtime, real-feed and external provider verification remain outstanding. This tranche does not establish profitability or production readiness.


## Dec 2 addendum — European calendar and diagonal options

The Options Lab now accepts a bounded per-leg `days_to_expiry` override. It recognizes a conventional long-later/short-nearer calendar (same strike) or diagonal (different strikes), prices each European leg with its own expiry, and reports the P/L curve at the nearest expiry. Longer-dated legs are marked with remaining-time BSM value using the user-supplied IV held constant; nearer legs are settled at intrinsic value in the scenario.

This is deliberately limited: at most two distinct expiries, European exercise only, no path-dependent volatility/skew evolution, early assignment, margin, taxes, lot rules, liquidity or settlement. It is not a broker payoff/margin calculator and not evidence of strategy profitability. Regression coverage is included in the options suite; exact-head CI is recorded separately after GitHub Actions completes.


## Dec 2 addendum — Per-leg expiry options and exact-head CI

Implementation head: `e82a2de4ac468351897b320204ab8fd1232ab571`.

- Added optional, bounded `days_to_expiry` per option leg while preserving the shared-expiry request format for existing callers.
- Recognizes conventional European calendar and diagonal structures only when the long leg expires later than the short leg and both legs share the same option type. Same strike is calendar; different strikes are diagonal. Other cross-expiry two-leg combinations remain custom rather than being mislabeled as vertical spreads or straddles.
- At most two distinct expiries are accepted. The displayed scenario is explicitly at the nearest expiry: the near leg uses intrinsic value and later legs are re-priced with remaining time using their individual user-supplied IV held constant.
- Options Lab exposes per-leg expiry overrides, identifies the curve as a nearest-expiry mark-to-model scenario, and displays each leg's expiry.
- Updated the market/strategy capability registry and contract tests to mark this as `implemented_limited`, not full multi-expiry/volatility-surface support.

Exact-head GitHub Actions evidence:
- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46852687625): passed. Backend keyless suite **443 passed, 2 warnings**; RAG **40 passed**; TypeScript check and Vite production build passed; Windows launcher parse passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46852687246): **664 passed, 3 warnings in 11.02 s**.
- [Research Schema](https://github.com/unknown-100105/FinAI/actions/runs/46852687605), [Concept Bottleneck](https://github.com/unknown-100105/FinAI/actions/runs/46852687278), and [Knowledge Substrate](https://github.com/unknown-100105/FinAI/actions/runs/46852687216): passed.

The first core run on the preceding commit caught one stale registry test that still expected calendar/diagonal to be deferred. The implementation and registry were retained; the contract assertion was corrected to `implemented_limited`, then all five workflows passed on the exact head above.

Remaining options boundaries: no American early exercise/assignment, calibrated IV surface or skew dynamics, path simulation, dynamic hedging, margin, exchange lot validation, taxes, liquidity/market impact or settlement model. The nearest-expiry curve is a conditional model scenario, not a full strategy valuation or evidence of profitability. No live quotes or broker execution are connected.


## Dec 2 addendum — Responsive Trading Intelligence build cleanup

Implementation head: `1f2915f2136c01c344ba0439fa7d565819b9f16b`.

The frontend build had emitted an esbuild CSS syntax warning from an unmatched parenthesis in the Trading Intelligence tablet breakpoint. Fixed the `.ti-form-grid` `repeat(2,minmax(0,1fr))` declaration. The exact-head frontend build now completes without the prior CSS syntax warning.

Exact-head verification:
- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46853133645): passed — backend **443 passed, 2 warnings**; RAG **40 passed**; TypeScript check and Vite production build passed without CSS syntax warnings; Windows launcher parse passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46853133687): **664 passed, 3 warnings in 8.02 s**.
- [Research Schema](https://github.com/unknown-100105/FinAI/actions/runs/46853133654), [Concept Bottleneck](https://github.com/unknown-100105/FinAI/actions/runs/46853133665), and [Knowledge Substrate](https://github.com/unknown-100105/FinAI/actions/runs/46853133738): passed.

The two backend warnings are the existing Starlette anyio alias deprecation and pytest collection warning; full regression also reports the existing PEFT/Transformers compatibility warning. No Windows runtime or external-provider verification is implied.


## Dec 2 addendum — Multi-market scanner

Added a keyless batch scanner at POST /api/v1/trading-intelligence/scan and integrated a React scanner workspace.

- Implemented: bounded 2–10 instrument universe; individual OHLC quality/freshness checks; optional higher-timeframe direction confirmation; deterministic cross-sectional ranking; positive-correlation concentration gate on aligned caller-supplied returns; shared risk and notional allocation; explicit NO_TRADE and portfolio-block reasons.
- Tests: scanner API contract, higher-timeframe conflict and timeframe ordering, duplicate symbols, correlation rejection, active-position limits, shared risk/notional budget, stale data, strict schema and provider/live-execution disclaimers.
- Integrated: Trading Intelligence navigation panel, typed frontend client, synthetic demo universe and user-supplied JSON workflow.
- Not implemented: live/event/news feeds, calibrated ranking/confidence, covariance optimization, broker execution, taxes, borrow, market impact and live order-book/latency simulation. Sector/issuer scanner caps and local paper-account snapshot loading were added in the follow-up below.
- Correlation is only computed for at least 20 aligned return observations. Unavailable pairs are marked NOT_COMPARABLE; no values are inferred. Scores are heuristic, not probabilities or expected returns.

The scanner does not replace the shared-cash portfolio backtest or mutate the persistent paper ledger. It can now load the local paper-account risk snapshot; it does not create orders. Exact-head verification for code commit 41e826dbf63f6aebd59be49b0f70428838a962d7:
- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46864312942): passed — backend **449 passed, 2 warnings**; RAG contract suite, TypeScript check, Vite production build and Windows launcher parse passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46864312787): **670 passed, 3 warnings in 11.55 s**.
- [Research Schema](https://github.com/unknown-100105/FinAI/actions/runs/46864326093), [Concept Bottleneck](https://github.com/unknown-100105/FinAI/actions/runs/46864326129), and [Knowledge Substrate](https://github.com/unknown-100105/FinAI/actions/runs/46864326274): passed.
- The additional PR-triggered Core Validation at [this run](https://github.com/unknown-100105/FinAI/actions/runs/46864326165) also passed.

The full-suite warnings are existing dependency/compatibility warnings; passing CI validates software contracts and builds, not profitability, live feeds, broker safeguards or Windows runtime behavior.


## Dec 2 addendum — Scanner portfolio risk and paper-account integration

Implementation head: `a224d0c63e92cbcc46900aa177dd49dfbe2c91c7` (risk engine/API/tests in `8e73ca0d11cdf9c64d52fe09e4d97e0d4e20460a`; paper snapshot UI integration in the head above).

- **Implemented:** caller-supplied current gross exposure snapshots, sector/issuer exposure caps applied to existing plus proposed notional, explicit portfolio kill switch and maximum-drawdown gate. Unknown current exposure, incomplete existing classifications or missing candidate classifications fail closed when the corresponding cap is active.
- **Integrated:** the React scanner's Load paper-account risk action reads the existing paper portfolio/control APIs and pre-fills equity, open positions, labels, concentration limits, drawdown and paused/triggered state. The snapshot remains editable and its paper/simulated price source is displayed.
- **Tested:** regression covers global kill switch, drawdown threshold and missing drawdown state, sector and issuer cap rejection, unknown existing holdings, incomplete labels and missing candidate classification. Existing paper-ledger APIs remain the source of local paper-account state.
- **Verified:** exact-head [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46872712169) passed — backend/keyless **455 passed, 2 warnings**, hybrid RAG **40 passed**, TypeScript/Vite production build and Windows launcher parse passed. Exact-head [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46872712086) passed — **676 passed, 3 warnings in 7.33 s**. [Research Schema](https://github.com/unknown-100105/FinAI/actions/runs/46872720887), [Concept Bottleneck](https://github.com/unknown-100105/FinAI/actions/runs/46872720811), and [Knowledge Substrate](https://github.com/unknown-100105/FinAI/actions/runs/46872720798) passed.
- **Outstanding:** this snapshot uses simulated fills and/or user-supplied marks, not live prices. It is not an exchange/broker position sync or broker-side kill switch; no automatic liquidation is attempted. Event/news feeds, calibrated signal confidence, covariance optimization, real-time market data and brokerage execution remain external/deferred.

| Feature | Implemented | Tested | Integrated | Verified | External limitation |
|---|---|---|---|---|---|
| Scanner sector/issuer concentration gate | Yes | Yes | Scanner API/UI | Exact-head CI passed | User labels and gross values must be accurate |
| Scanner drawdown/kill-switch gate | Yes | Yes | Scanner API/UI | Exact-head CI passed | Caller or local paper snapshot; not broker-side enforcement |
| Local paper-account snapshot loader | Yes | API/build contracts | Trading Scanner workspace | Exact-head frontend/core CI passed | Paper/simulated marks only; no live brokerage sync |

No production-readiness claim is made. The PR remains draft and unmerged; main remains unchanged.


## Dec 2 addendum — Paper-trade journal and attribution

**Implemented / tested / integrated / CI-verified on code head `3da9444d88c0acff92dcdaf81e87e2e6dceba6df`:**
- Persistent SQLite journal for paper fills, with immutable linked-order snapshots.
- Strategy/setup/thesis/entry and exit reason/emotional state/lesson/rating/tags fields.
- Open-to-partially-closed-to-closed review lifecycle by attaching later SELL fills.
- Descriptive attribution by strategy, setup, exit reason and tags; includes unlinked sell-order coverage.
- React journal editor and attribution workspace inside Paper Trading.
- Separate journal export endpoint; paper-account export remains a separate file.

**Outstanding boundaries:** only local paper fills; manual order grouping can misattribute multiple strategies in the same symbol; average-cost accounting is not tax-lot accounting; no broker sync, live prices or predictive performance validation.


### Exact implementation CI evidence — code head 3da9444

- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46882742558): backend/keyless 465 passed; hybrid RAG 40 passed; TypeScript/Vite build passed; Windows launcher parse passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46882742639): 686 passed, 3 warnings in 11.97 s.
- [Research Schema / STAIR](https://github.com/unknown-100105/FinAI/actions/runs/46882742379), [Concept Bottleneck](https://github.com/unknown-100105/FinAI/actions/runs/46882742365), and [Knowledge Substrate](https://github.com/unknown-100105/FinAI/actions/runs/46882742630): all passed.

The subsequent documentation-evidence commit is documentation-only; the verified implementation commit remains the direct parent.


## Dec 2 addendum — Persistent trading alerts

**Implemented / tested / integrated / CI-verified on code head `2930a4c7a8a4478030b804ada5d7db98e55e5176`:**

- Persistent SQLite threshold rules and immutable trigger-event history in the local paper database, without changing the paper ledger schema or backup format.
- API supports rule creation/listing, explicit timestamped mark evaluation, re-arming and cancellation. Mark batches reject stale timestamps atomically.
- React Trading Intelligence workspace exposes alert creation, user-mark evaluation, status, re-arm/cancel actions and recent trigger history.
- Six alert regression tests cover threshold crossing, initial condition already met, re-arm semantics, cancellation, timezone/monotonic checks, batch atomicity, strict input validation and the active-rule cap.

| Feature | Implemented | Tested | Integrated | Verified | Outstanding boundary |
|---|---|---|---|---|---|
| Persistent price-threshold alert rules | Yes | Yes | Trading Intelligence API + React workspace + local SQLite | Exact-head CI passed | User marks only; no polling/feed |
| Trigger history and one-shot re-arm lifecycle | Yes | Yes | Same alert workspace | Exact-head CI passed | No push/email/SMS delivery or scheduler |

### Exact-head CI — code head `2930a4c7a8a4478030b804ada5d7db98e55e5176`

- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46894070298): backend/keyless **471 passed, 2 warnings**; hybrid RAG **40 passed**; frontend production build and Windows launcher parse passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46894070275): **692 passed, 3 warnings in 10.67 s**.
- [Research Schema](https://github.com/unknown-100105/FinAI/actions/runs/46894070120), [Concept Bottleneck](https://github.com/unknown-100105/FinAI/actions/runs/46894070083), and [Knowledge Substrate](https://github.com/unknown-100105/FinAI/actions/runs/46894070135): passed.

The first core attempt failed only because one test asserted the textual representation of a numeric mark; the test was corrected to compare numeric value. The exact code head above passed all five workflows. Alerts remain local, user-marked rules—not live exchange notifications, broker controls or trade execution. PR #27 remains draft/open/unmerged; `main` is untouched.


## Dec 2 addendum — Paper-account alert integration (exact code head `a0de1efc4c7cc6323054d363a7f346976d33f17f`)

The previous alert tranche is now connected to both newly committed paper fills and complete-set paper-account mark-to-market updates.

- A newly committed paper fill evaluates matching active symbol rules using the ledger's fill timestamp and `paper_fill` provenance. Idempotent retries are skipped, so one simulated fill cannot generate duplicate alert observations.
- A complete-set `/api/v1/paper-trading/mark-to-market` update evaluates rules for each marked symbol using the persisted ledger mark timestamp and `user_provided` provenance.
- Ledger fill/mark commits are authoritative. Alert evaluation runs after the ledger commit; stale per-rule timestamps or auxiliary alert-store failures are reported as skipped/unavailable and never roll back a valid paper ledger transaction.
- The existing SQLite alert event table migrates its source constraint without dropping prior user/synthetic trigger history. The public mark API still rejects callers trying to spoof the internal `paper_fill` source.
- Paper Trading and Portfolio risk-control UI now report alert trigger counts. Alert history distinguishes paper-fill provenance from explicit user marks.

| Feature | Implemented | Tested | Integrated | Verified | Remaining boundary |
|---|---|---|---|---|---|
| New paper fill → matching threshold alerts | Yes | Yes, including idempotent replay | Paper order API + Alerts workspace + Paper Trading notice | Exact-head CI passed | Fill price is a simulation input, not a quote |
| Paper mark-to-market → matching threshold alerts | Yes | Yes, multi-symbol batch | Paper risk API + Portfolio risk-control UI | Exact-head CI passed | Only user-entered marks; no feed polling |
| Existing alert event schema migration | Yes | Yes, prior history retained | SQLite startup migration | Exact-head CI passed | Local SQLite only |

### Exact-head CI — implementation head `a0de1efc4c7cc6323054d363a7f346976d33f17f`

- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46905457088): backend/keyless **474 passed, 2 warnings**; hybrid RAG **40 passed**; TypeScript check and Vite production build passed; Windows PowerShell launcher parsing passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46905457250): **695 passed, 3 warnings in 10.09 s**.
- [Research Schema Checks](https://github.com/unknown-100105/FinAI/actions/runs/46905457223), [Concept Bottleneck Research](https://github.com/unknown-100105/FinAI/actions/runs/46905457195), and [Knowledge Substrate Research](https://github.com/unknown-100105/FinAI/actions/runs/46905457180): all passed.

Warnings remain dependency/pytest-collection deprecations (Starlette/AnyIO, FastAPI test collection and PEFT/Transformers compatibility), not failures in this tranche. CI validates software contracts and frontend build only; it does not verify real feeds, notifications, brokerage execution, profitability or Windows runtime behavior. PR #27 remains draft/open/unmerged; `main` is untouched.


## Dec 2 addendum — Pairs statistical-arbitrage research lab

The Trading Intelligence workspace now has an end-to-end pairs research path. The code implementation head is 583c97bc828d178e252109e20a4e94afd41cc928; the subsequent documentation head validated below is dd76a31928c68ad6bb5693eb0c0df5148eb5c407.

- Added a standard-library OLS log-price hedge-ratio and AR(1) residual half-life diagnostic.
- Parameters are fit only on the calibration window and frozen for the later holdout. The endpoint reports holdout z-scores and indicative hedge ratios, but no p-value or expected-return claim.
- Added strict UTC timestamp alignment, chronological OHLCV validation, stale/future and irregular-gap abstention, minimum holdout and variance checks, positive-beta and mean-reversion gates, and a two-leg transaction-cost/slippage buffer.
- Added POST /api/v1/trading-intelligence/pairs/analyze and a Pairs Research Lab in the React Trading Intelligence workspace. The synthetic sample is explicitly labeled; no market provider is called.
- Kept pairs/statistical arbitrage marked research_only. Formal cointegration tests, structural-break analysis, point-in-time pair discovery, paired backtesting, borrow/locate, funding, margin, tax, market impact and live execution remain outstanding.
- No new runtime dependency was added.

| Feature | Implemented | Tested | Integrated | Verified | Outstanding boundary |
|---|---|---|---|---|---|
| OLS log-price hedge ratio and AR(1) half-life diagnostic | Yes | Yes, deterministic fixtures | Pairs API + registry | Exact-head CI passed | Not a formal cointegration test |
| Frozen calibration / holdout z-score | Yes | Yes, no-refit assertion | React Pairs Research Lab | Exact-head CI passed | Not a walk-forward strategy backtest |
| Pair data-quality and cost abstention | Yes | Yes, including stale/future, alignment, gaps and costs | API returns explicit NO_TRADE reasons | Exact-head CI passed | No venue-specific cost or borrow model |
| Two-leg signal explanation and hedge ratios | Yes | Yes | UI displays leg directions and indicative ratios | Frontend production build passed | No order quantities or orders are created |

### Exact-head CI — documentation head dd76a31928c68ad6bb5693eb0c0df5148eb5c407

- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46916557052): backend/keyless **485 passed, 2 warnings**; hybrid RAG **40 passed**; TypeScript/Vite frontend build passed; Windows PowerShell launcher parsing passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46916557353): **706 passed, 3 warnings in 7.51 s**.
- [Research Schema Checks](https://github.com/unknown-100105/FinAI/actions/runs/46916557202), [Concept Bottleneck Research](https://github.com/unknown-100105/FinAI/actions/runs/46916557143), and [Knowledge Substrate Research](https://github.com/unknown-100105/FinAI/actions/runs/46916557196): all passed.

The warnings remain dependency/pytest collection deprecations and are not failures in the pairs path. CI proves software contracts and buildability, not statistical validity, profitability, live data quality, broker safety or Windows runtime behavior. PR #27 remains draft/open/unmerged; main remains untouched.


## Dec 2 addendum — paired statistical-arbitrage holdout backtest

A deterministic two-leg holdout simulator is now integrated into the Pairs Research Lab.

| Feature | Implemented | Tested | Integrated | Verified | Outstanding boundary |
|---|---|---|---|---|---|
| Fixed-calibration paired holdout backtest | Yes | Deterministic entry/exit and no-refit tests | /pairs/backtest + React panel | Yes — exact-head CI passed on 63528680599221118ce2c7c380d86610287ff47a | Not formal cointegration or profitability evidence |
| Next-bar-open fills | Yes | Signal timestamp precedes fill timestamp | API response and trade table | Yes — exact-head CI passed on 63528680599221118ce2c7c380d86610287ff47a | Assumes simultaneous fills of both legs |
| Fees, slippage and borrow cost | Yes | Cost and borrow sensitivity assertions | Trade attribution + controls | Yes — exact-head CI passed on 63528680599221118ce2c7c380d86610287ff47a | User-supplied assumptions; no locate, margin, collateral or venue schedule |
| NO_TRADES gates | Yes | Borrow, cost, unstable-model and data-gap cases | API + UI | Yes — exact-head CI passed on 63528680599221118ce2c7c380d86610287ff47a | No live market data or orders |

The engine freezes calibration parameters, requires explicit assumed short-borrow availability, charges annualized borrow against the short leg, and never creates orders. It remains research-only. Live locate, margin/collateral, taxes, corporate actions, market impact, legging risk and formal cointegration testing remain outstanding.


### Exact-head verification — paired backtest + Pairs Research Lab UI

Verified code/UI head: 63528680599221118ce2c7c380d86610287ff47a.

- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46926914625): backend/keyless **492 passed, 2 warnings**; hybrid RAG **40 passed**; frontend production build and Windows launcher parser passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46926818519): **713 passed, 3 warnings in 9.72 s**.
- [Research Schema Checks](https://github.com/unknown-100105/FinAI/actions/runs/46926914590): passed.
- [Concept Bottleneck Research](https://github.com/unknown-100105/FinAI/actions/runs/46926914663): passed.
- [Knowledge Substrate Research](https://github.com/unknown-100105/FinAI/actions/runs/46926914781): passed.

The paired backtest adds seven regression tests. All are included in backend and full-suite runs. The three full-suite warnings remain dependency/pytest-collection deprecations; no new dependency was added. A separate duplicate full-regression run for the same code head was still in progress when this audit entry was written; the completed full-regression run linked above already passed on the exact same SHA.

This verifies the code contract and production frontend build only. It does not validate cointegration, profitability, borrow availability, simultaneous fills, margin, venue-specific execution, real market feeds, brokerage safety or Windows runtime behavior. PR #27 remains draft/open/unmerged; main remains untouched.

## Dec 2 late addendum — pairs hedge-ratio stability guard

Implemented on the completion branch after the paired backtest tranche:

- Added a calibration-only split-window OLS beta stability sensitivity in trading_intelligence/pairs.py. It compares first-half and second-half calibration betas; holdout observations are not used.
- Drift <=25% is STABLE, >25–50% is CAUTION, >50% or sign/zero crossing is UNSTABLE. If either half cannot support OLS, the result is UNAVAILABLE.
- UNSTABLE/UNAVAILABLE produces explicit NO_TRADE in the diagnostic and blocks the paired holdout simulator. CAUTION remains a visible warning.
- Added two regression tests: injected calibration slope shift blocks the diagnostic, and the same unstable calibration blocks the backtest even when short borrow is assumed available.
- Updated the React Pairs Research Lab typed response and display to expose both half-window betas, drift and thresholds.
- No new dependencies, data providers, brokerage integration or orders.

**Interpretation boundary:** this is a split-window coefficient sensitivity check, not a formal Chow/CUSUM/Bai–Perron structural-break test, not an Engle–Granger/ADF/Johansen cointegration test, and not evidence of a profitable or stable economic relationship. The 25%/50% thresholds are engineering guardrails and require independent calibration.

Exact-head push CI passed on implementation head 44abaac268dc74e4483f1980d8028aea3271f03d:
- Core Validation: https://github.com/unknown-100105/FinAI/actions/runs/46933650440 — backend/keyless 494 passed, 2 warnings; hybrid RAG 40 passed; TypeScript/Vite production build and Windows launcher parser passed.
- Full Python Regression: https://github.com/unknown-100105/FinAI/actions/runs/46933650438 — 715 passed, 3 warnings in 11.62 s.
- Knowledge Substrate Research: https://github.com/unknown-100105/FinAI/actions/runs/46933650448 — passed.
- The core run initially failed frontend dependency installation on an npm 404 for @babel/helper-globals 7.29.17. A Node 20-compatible 7.29.7 npm override was added; the exact implementation head above passed installation and the frontend production build.

These are CI checks, not market validation. Research Schema and Concept Bottleneck are PR-event workflows and were not re-triggered by this contents-API push; their prior PR run on b34392d96841fde76e5e156b9b2a6e9045d795e9 passed, and this tranche does not change those research modules. The pairs strategy remains research_only.


## Dec 3 — Pair-universe discovery with dependence-robust FDR gate

- Added `POST /api/v1/trading-intelligence/pairs/discover` for 2–25 synchronized pair candidates in one asset-class/timeframe/source universe.
- Added dependency-free BH and BY p-value adjustment. BY is the strict candidate gate because it is conservative under arbitrary dependence; BH is displayed as a comparison.
- A pair that passes its single-test 5% Engle–Granger threshold but fails the BY-adjusted q threshold is downgraded to explicit `NO_TRADE`. Fewer than two valid tests fails closed.
- Duplicate unordered pairs and mixed universes are rejected before analysis. The endpoint creates no orders and consumes only caller-supplied or synthetic bars.
- Added unit/API tests for known BH/BY values, monotonicity, invalid p-values, family-size failures, duplicate pairs, mixed universes and the FDR candidate gate.
- Integrated a pair-universe JSON mode and BY/BH comparison table into the React Pairs Research Lab.

**Limitations:** the universe must be predeclared; FDR cannot remove post-hoc data-mining/selection bias, survivorship bias, non-stationarity or model misspecification. No Johansen system test, point-in-time universe builder, borrow/locate verification, margin/collateral, legging-risk or live feed is implied. Pairs remains research-only.


### Exact-head verification — pair-universe BY FDR discovery (Dec 3, 2026)

Branch: `work/finai-completion-research`  
Implementation/UI head: `b3abd6f9194c3f9445bc856f8498f8eb9af3b909`

- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46953101050): backend/keyless **514 passed, 12 warnings**; hybrid RAG **40 passed**; frontend production build and Windows launcher parse passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46953101206): **735 passed, 13 warnings in 7.81 s**.
- [Research Schema](https://github.com/unknown-100105/FinAI/actions/runs/46953101078), [Concept Bottleneck](https://github.com/unknown-100105/FinAI/actions/runs/46953101088), and [Knowledge Substrate](https://github.com/unknown-100105/FinAI/actions/runs/46953101075): passed.
- The earlier `8a94b1726b9fdab5a930bf706cb3722ae1fdbc0d` run failed at collection because a disclaimer string contained an unescaped source newline. The string was repaired in `a47be7f6858e6b8914777b9ed360ee15c3081b0c`; push and PR core/full-regression runs passed after the fix. No failing head is represented as verified.

This validates the API/UI contracts and CI build only. It does not validate Engle–Granger test power on market data, profitability, point-in-time universe quality, live borrow/locates, broker safety, real feeds or Windows runtime behavior.


### Exact final-head verification — pair-universe FDR and reproducible manifest (Dec 3, 2026)

Branch: `work/finai-completion-research`  
Head: `bdf0dd2444d699f4d45dddd584d11b2baefef2ca`  
PR: [#27 — draft, open, unmerged](https://github.com/unknown-100105/FinAI/pull/27)  
Base/main SHA at verification: `3d7cad63354ccabe82c309c785096b26dbf6028f` (unchanged)

- Pair discovery accepts 2–25 candidates from one asset-class/timeframe/source universe and requires a matching calibration-bar count.
- Each pair uses calibration-only Engle–Granger inference. BY-adjusted p-values gate candidates; BH is displayed as a comparison.
- The whole family fails closed if any test is invalid/unavailable or fewer than two valid tests remain. No partial subset is adjusted. A candidate that fails the BY gate is explicitly downgraded to `NO_TRADE`.
- The response includes a reproducible SHA-256 membership digest and request digest. These identify submitted pair membership and exact submitted analysis inputs; provenance is explicitly `USER_SUPPLIED_UNVERIFIED`, and pre-registration is explicitly **not verified**. The hashes do not establish source authenticity, historical universe completeness or pre-registration.
- The React Pairs Research Lab supports single-pair diagnostics/backtests and pair-universe discovery, displays raw p, BH q, BY q, the family-complete status and both digests.
- Added tests for known BH/BY values, monotonicity, invalid p-values, FDR candidate abstention, incomplete-family fail-closed behavior, calibration-window consistency, duplicate/universe rejection, API contracts and manifest stability.

**Exact-head CI:**
- [Core Validation](https://github.com/unknown-100105/FinAI/actions/runs/46954351963): backend/keyless **519 passed, 12 warnings**; hybrid RAG **40 passed**; frontend production build and Windows launcher parse passed.
- [Full Python Regression](https://github.com/unknown-100105/FinAI/actions/runs/46954351803): **740 passed, 13 warnings in 10.77 s**.
- [Research Schema](https://github.com/unknown-100105/FinAI/actions/runs/46954351670), [Concept Bottleneck](https://github.com/unknown-100105/FinAI/actions/runs/46954351600), and [Knowledge Substrate](https://github.com/unknown-100105/FinAI/actions/runs/46954351955): passed.

The warnings are existing dependency/pytest-collection warnings. These CI results validate software contracts and build/parse workflows only. They do not establish cointegration power on real market data, strategy profitability, point-in-time universe correctness, borrow/locate availability, margin/collateral safety, live feeds, broker execution or Windows runtime correctness. Pairs remains research-only; live brokerage remains disabled.

## Dec 16 — capability readiness UX and local-model network boundary

The optional local model adapter now rejects hostname endpoints and accepts literal loopback IPs only. It disables HTTP redirects for model-list probes and chat-completion requests so a local service cannot redirect prompts or retrieved evidence to another host. Regression tests cover hostname rejection and redirect blocking.

The Overview page now consumes `/api/v1/system/readiness` so independent capability states can be shown alongside (not conflated with) core API health. These changes do not add a model runtime, live market provider, hosted inference or broker connection. Exact-head CI and Windows interactive verification remain required.



## Dec 16 — true local inference smoke probe

The opt-in local model probe now validates the exact configured model ID through the loopback `/v1/models` endpoint and sends a fixed, non-sensitive prompt to `/v1/chat/completions`. The API reports READY only after a non-empty completion; it never returns the probe text to the UI. The probe does not transmit user questions or retrieved evidence. It verifies availability, not model quality or financial accuracy.
