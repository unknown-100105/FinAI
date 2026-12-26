# FinAI AI/model and technology decision matrix

**Status date:** 2026-12-02  
**Scope:** Reference catalog and decision record. The 32 categories below are a checklist, not a requirement to install or implement every model. FinAI should select the smallest effective set for a validated use case.

## Decision principles

1. Deterministic finance arithmetic, risk limits, accounting and policy checks must not depend on an LLM.
2. Trading/strategy models and AI models are different layers. A strategy such as trend following or mean reversion is not an AI model; an ARIMA, GARCH, random forest or neural network is a model used to estimate or classify something.
3. Do not select a model by popularity or leaderboard alone. Freeze task-specific data and leakage-safe splits, compare against a simple baseline, report failures and abstention, and integrate only when it improves the relevant task.
4. Never fabricate performance numbers. Where no reproducible benchmark exists, record **not measured**.
5. The 620+ model inventory is a catalog for discovery and routing, not a set of models to load together.
6. Hosted inference is optional until a platform-operated service, budget, privacy terms and reliability policy are explicitly available. No paid account, paid resource or billing is authorized.
7. The ₹0 path must remain useful without hosted inference or live market data: deterministic calculators, local SQLite paper ledger, synthetic fixtures, and keyless retrieval/research. Real-time market feeds and remote inference cannot be promised lifetime-free.

## Current technology decisions

| Subsystem | Current choice | Alternatives considered | Why this choice | Evidence / limitations |
|---|---|---|---|---|
| API and research orchestration | Python + FastAPI | Rust, Go, Java, Node | Existing API and finance/research ecosystem; fast iteration and direct Python model interoperability | CI exercises backend contracts; no cross-language throughput benchmark yet |
| User interface | React + TypeScript | Vue, Svelte, server-rendered templates | Existing workspace and typed API contracts; broad chart/UI ecosystem | Production build passes in CI; no browser accessibility/performance audit yet |
| Local paper-account persistence | SQLite | PostgreSQL, MySQL, document stores | Zero-service setup, transactional local ledger, easy Windows clone-and-run | SQLite persistence, restart and backup tests run in CI; multi-user concurrent hosted operation is not established |
| Retrieval | FTS5 + optional FAISS + hybrid/RRF | BM25-only, dense-only, external vector DB | Local/keyless lexical baseline plus optional semantic retrieval; no required paid service | Retrieval tests/fixtures run in CI; domain-wide recall and freshness are not yet established |
| Finance and paper risk calculations | Decimal-backed deterministic Python engines | LLM arithmetic, floating-point-only helpers, remote calculation API | Reproducible, inspectable, keyless; risk gates must be deterministic | Unit/API regression evidence exists; independent financial reference validation remains a release task |
| Pairs econometrics | statsmodels.tsa.stattools.coint Engle–Granger residual ADF on calibration data | Correlation-only screening, hand-written ADF critical values, Johansen system test | Established MacKinnon p-values/critical values, AIC lag selection, no hand-coded asymptotic table; missing/invalid inference fails closed | BSD-3-Clause; CPU-only and keyless. The dependency adds NumPy/SciPy/pandas/patsy. Seeded cointegrated and independent-random-walk fixtures test both rejection and non-rejection; no general power/size benchmark or production latency claim. Pair-universe discovery reports BH and applies conservative BY false-discovery-rate gating; Johansen remains unimplemented |
| Performance-sensitive core | Rust **deferred** | Python, C++, Go | No measured bottleneck currently justifies FFI, build-chain and Windows packaging cost | No Rust production component yet. Benchmark Python first; adopt Rust only for a measured, safety-critical or latency-critical boundary |
| Hosted inference | Optional remote provider adapters; managed multi-provider service **not yet end-to-end verified** | Single-provider hard dependency, local large model runtime | User requires cloud-first weights/secrets and no large local downloads; deterministic functions must survive provider outage | No platform-operated inference capacity is provisioned. Keyless hosted inference needs an operator/provider arrangement and may cost money |
| Market data | Caller-supplied candles and synthetic fixtures | Paid exchange/vendor feeds, public/free endpoints | No keys or recurring spend required for tests and research | Not live quotes. Free endpoints may have limits, region restrictions, delays or terms that change |
| Packaging | Windows PowerShell launcher + Python/Node setup | Docker-only, WSL-only, managed cloud | Windows 11 is the primary hands-on target; avoid mandatory WSL or containers | Launcher parsing passes CI; actual Windows runtime remains unverified by the user |

## Model selection profiles — intended default behavior

| Profile | Intended behavior | Availability status |
|---|---|---|
| **Recommended / Best for Me** (default target; API accepts `RECOMMENDED` and legacy `BALANCED`) | Deterministic engines for arithmetic, risk and policy; Python CPU research and local retrieval; optional remote specialist inference only when a healthy, authorized provider is configured. No large local model downloads. | The selector normalizes `RECOMMENDED` to the stable `BALANCED` profile so existing clients remain compatible; regression tests cover identical safety behavior. Live resource telemetry and user override surface remain outstanding |
| Fast / Low-resource | Deterministic rules, bounded FTS5 retrieval, small payloads, no model escalation | Can be approximated by existing keyless paths; named profile UI not complete |
| High-accuracy / Research | Compare validated statistical/ML candidates and optionally use remote specialist reasoning; preserve holdout and uncertainty reports | Research-only; candidate model comparisons and remote provider availability remain outstanding |
| Offline-only | Deterministic calculations, SQLite, fixtures, local lexical retrieval; all hosted inference and live feeds marked unavailable | Core keyless paths exist; end-to-end offline acceptance on a clean Windows machine remains outstanding |

The previously supplied development machine constraints are Windows 11, Intel i5-12450HX, 16 GB RAM and RTX 4060 Laptop GPU with 8 GB VRAM. The cloud-first requirement takes precedence for large AI inference: these resources are for development, UI, CPU research and optional small experiments, not a requirement to download model weights. Any optional local experiment must profile peak RAM/VRAM and fall back to CPU or abstain. No measured memory or latency claims are published here.

## 32-category model/intelligence reference catalog

| # | Category | FinAI applicability and decision | Status |
|---:|---|---|---|
| 1 | Language & Reasoning | Multilingual finance explanation, query understanding and narrative synthesis; must be grounded in deterministic outputs and retrieved evidence | Partial: routing/RAG and optional LLM pathways; multilingual quality and provider-backed reasoning not fully verified |
| 2 | Transformer architectures | Candidate family for hosted language/sequence tasks; not a default dependency | Catalog only; no finance-specific transformer benchmark |
| 3 | Classical ML | Random forest, SVM, gradient-boosted trees for suitability, anomaly and signal classification only with leakage-safe labels | Not integrated; dataset and benchmark required |
| 4 | Deep Learning | CNN/RNN/LSTM/GRU/temporal nets only where a time-series task beats statistical baselines | Not integrated as a validated finance predictor |
| 5 | Sequential & Time-Series | Trend, volatility, regime and sequential forecasting are relevant | Partial: deterministic indicators and historical candle screens; no validated forecasting model |
| 6 | Statistical Forecasting | ARIMA/SARIMA, regression and related baselines should be compared before heavier models | Partial: classical OLS and calibration-only Engle–Granger residual ADF gate for pairs; ARIMA/SARIMA/GARCH forecasting models are not integrated or benchmarked |
| 7 | Graph & Network | Exposure relationships, portfolio concentration and dependency networks | Research-only graph/stress prototypes; no production dynamic graph model |
| 8 | Causal AI | Counterfactual systemic-risk and causal path explanations | Research-only; no validated causal discovery or production SCM |
| 9 | Bayesian & Probabilistic | Uncertainty, posterior estimates and scenario distributions may support risk reporting | Not integrated as a calibrated production model |
| 10 | Reinforcement Learning | Strategy-policy experiments only in offline simulation with hard risk constraints | Deferred; no live or paper execution authority |
| 11 | Multi-Agent | Specialist orchestration may help separate data, risk, retrieval and explanation roles | Architecture candidate; no autonomous trading agents |
| 12 | Anomaly & Fraud | Transaction anomalies and account/security signals are relevant to finance | Deterministic security/policy checks exist; learned anomaly model not integrated |
| 13 | Clustering & Unsupervised | Regime grouping and exposure segmentation | Not integrated/benchmarked |
| 14 | Dimensionality Reduction & Representation | Embedding compression and feature representation | Embeddings are used by retrieval; no separate dimensionality-reduction model selected |
| 15 | Generative AI | Optional language generation for explanations and document assistance | Optional provider-dependent path; image/video generation is not a FinAI requirement |
| 16 | Computer Vision | No current market/account use case requiring image recognition | Out of scope unless a concrete document/image workflow is approved |
| 17 | Speech & Audio | No current voice trading or speech-analysis requirement | Out of scope |
| 18 | Multimodal | Could combine text, tables and financial documents when a verified workflow requires it | Not a core dependency; image/audio modalities deferred |
| 19 | Embedding & Retrieval | Search financial knowledge and retrieve evidence | Partial: FTS5/FAISS/hybrid/RRF paths and fixtures; full corpus quality/freshness verification outstanding |
| 20 | Memory & Knowledge | Persist user-approved finance context, evidence and temporal facts | Partial: local SQLite/paper data and isolated provenance research; production memory governance/claim propagation incomplete |
| 21 | Optimization & Search | Portfolio allocation, constrained sizing and search over strategy candidates | Partial: deterministic portfolio/risk constraints and research rebalancing; no validated global optimizer |
| 22 | Robotics & Control | No physical actuator or robot control use case | Not applicable |
| 23 | Symbolic & Logic | Policy, authority, validation, hard trading guardrails | Partial: deterministic validation and risk gates; full policy/security audit outstanding |
| 24 | Decision Intelligence | Strategy suitability, abstention, explanation and minimum-sufficient model routing | Partial: technical screening and NO_TRADE gates; calibrated suitability and task-based model routing outstanding |
| 25 | Game Theory | Market interaction and adversarial strategy research may be exploratory | Deferred; no current release requirement |
| 26 | Digital Twin & Simulation | Historical backtests and paper trading | Partial: single/multi-asset research simulation and persistent paper ledger; no full operational digital twin |
| 27 | Financial & Quantitative | Financial calculations, indicators, position sizing, backtests and risk | Core priority: deterministic engines and research backtests exist; costs, contracts, taxes and market impact remain incomplete |
| 28 | Biological-Inspired | No validated finance use case justifies evolutionary/swarm/neural biology-inspired complexity | Not applicable for v1 |
| 29 | Self-Learning & Adaptive | Adaptive thresholds or online learning would require drift, feedback and safety controls | Deferred; no online self-modifying trading model |
| 30 | AI Architecture & Intelligence Frameworks | Task routing, provider abstraction, model registry, verification and fallback | Partial: router/orchestrator and device policy; managed multi-provider health/failover not fully verified |
| 31 | Non-model Intelligence Engines | Rules, deterministic finance, SQL, calculators, retrieval and state machines | Core and preferred for arithmetic, risk, policy and offline paths |
| 32 | Meta-intelligence | Automated model invention/selection across arbitrary tasks | Out of scope until a bounded, measurable use case exists |

## Candidate model families and evaluation gates

| Candidate | Appropriate task | Baseline to beat | Required metrics before integration |
|---|---|---|---|
| ARIMA/SARIMA | Univariate forecasting where stationarity/seasonality assumptions fit | Last-value, seasonal-naive, drift | Rolling-origin MAE/RMSE/MASE, interval coverage, p50/p95 latency, CPU/RAM |
| GARCH-family | Conditional volatility estimation | Rolling standard deviation / EWMA | QLIKE, realized-volatility error, VaR coverage, stability by regime |
| Regression/Bayesian | Factor or uncertainty estimation | OLS/simple shrinkage | Out-of-sample error, calibration/coverage, coefficient stability, leakage checks |
| Random forest / XGBoost / LightGBM / CatBoost / SVM | Classification/ranking with tabular features | Logistic/linear model and deterministic rules | PR-AUC, calibration, turnover-adjusted utility, walk-forward stability, CPU/RAM, license review |
| LSTM/GRU/Transformer/temporal nets | Sequence tasks only if enough data and a clear baseline advantage | Statistical forecast and tree model | OOS task metric, calibration, latency, peak RAM/VRAM, seed variance, reproducible weights |
| Graph/GNN and SCM | Exposure propagation or causal counterfactual research | Static correlation and deterministic stress graph | Held-out edge/claim accuracy, intervention tests, sensitivity, uncertainty and failure analysis |
| Monte Carlo / Bayesian | Scenario distributions and uncertainty | Deterministic stress grid | Coverage, convergence, seed variance, tail stability, runtime |
| LP/MILP/convex optimization | Allocation under explicit constraints | Equal-weight / current heuristic | Constraint violations, objective value, turnover, solver time, stability |
| RL | Simulated strategy policies | Fixed-rule strategies | Strict walk-forward, reward decomposition, drawdown, turnover, seed robustness, no live authority |

No candidate above is claimed integrated merely because it is listed. Dependencies such as XGBoost, LightGBM, CatBoost, PyTorch, OR-Tools or CVXPY must be justified by an actual module, license/security review and measured footprint before being added to the base installation.

## STAIR / “stair” clarification

Repository context resolves the typed term **“stair”** to **STAIR — Structure Aware Information Retriever**, referenced in Kumar et al., arXiv:2609.03874. The isolated `research/stair` package contains:
- immutable ToC/leaf schema and structural validation;
- a CPU/keyless BM25-style lexical baseline with title-only and ancestor+excerpt modes;
- a tiny six-query hand-authored Recall@1/Recall@3/MRR fixture benchmark.

This is **not** a paper-faithful reproduction. Synthetic-query generation, ToC-conditioned generative leaf selection, constrained decoding, suitable training data and SearchTome evaluation remain deferred. The fixture is not evidence of generalized retrieval improvement. A separate “STAI” acronym has not been established and must not be silently substituted for STAIR.

## Instrument acronym handling

“EPO” is not defined by the current repository evidence. Do not invent a proprietary instrument. Keep cash equities, IPO/new listings and options as separate taxonomy entries; implement contract-specific option/futures logic only with verified strike, expiry, multiplier, Greeks, margin, settlement and market-data metadata.

## Required decision record for every selected technology

Each adopted model/library/provider/language must record:
- task and measurable problem;
- baseline and alternatives rejected;
- dataset provenance, time split and leakage controls;
- task accuracy, calibration/uncertainty and abstention;
- p50/p95 latency and throughput under stated conditions;
- peak CPU/RAM/VRAM and fallback behavior;
- reliability, timeout/retry/circuit-breaker behavior and monitoring;
- licensing, security, privacy, interoperability and maintenance burden;
- permanent-free versus trial tier, quotas, region limits and recurring cost;
- offline/keyless path, limitations and rollback;
- exact commit, commands, CI run and benchmark artifact.

**Current evidence rule:** CI pass rates are software-contract evidence, not evidence that a trading strategy or predictive model is profitable, calibrated or production-safe.


### Options analytics decision (Dec 2, 2026)

**Selected:** small pure-Python Black-Scholes-Merton European pricer and intrinsic expiry payoff evaluator, with no new runtime dependency. This keeps the ₹0/keyless path deterministic and makes the numerical assumptions inspectable. The implementation uses the standard library (\`math.erf\`, \`exp\`, \`log\`) and reports model Greeks with explicit units.

**Alternatives considered:** (1) QuantLib or another derivatives library—broader calendars, curves, exercise and instrument coverage, but a larger dependency/build surface and more contract configuration; (2) a hosted pricing API—would add provider availability, privacy and recurring-cost dependencies; (3) local ML/LLM price prediction—unsuitable for deterministic payoff accounting and not a substitute for arbitrage-free pricing. The small BSM engine is preferable only for the bounded European, same-expiry educational use case; it is not a general derivatives valuation stack.

**Evidence and limits:** CI tests check standard BSM reference values, put-call parity, Greek signs, expiry intrinsic values, multi-leg recognition, breakeven/payoff calculations and strict API validation. These are correctness fixtures, not market calibration or execution evidence. No runtime or accuracy benchmark is claimed. Calendar/diagonal, American exercise, volatility surface/skew, early assignment, margin, lot-size and settlement remain out of scope.


### Pairs research model decision — Dec 2 baseline (superseded Dec 3)

The initial baseline used standard-library OLS on log prices, an AR(1) residual half-life diagnostic and a frozen holdout z-score screen. That OLS/AR(1) parameter-estimation layer remains in use, but the earlier decision to defer formal cointegration inference has been superseded by the Dec 3 Engle–Granger and pair-universe FDR implementation below.

### Pairs econometrics and universe-screening decision — Dec 3, 2026

**Problem:** prevent a single-pair residual p-value from being treated as sufficient evidence when many candidate pairs are screened, while keeping the workflow deterministic, keyless and leakage-aware.

**Selected:** `statsmodels.tsa.stattools.coint` for a two-step Engle–Granger residual ADF test on calibration bars only (constant in the first-stage regression, AIC lag selection and MacKinnon p-values/critical values). The OLS hedge ratio, residual normalization, AR(1) diagnostic and split-window beta sensitivity remain calibration-only; the later holdout is not used for the cointegration p-value. For a predefined batch of 2–25 pairs with matching calibration lengths, dependency-free Benjamini–Hochberg values are shown for comparison and Benjamini–Yekutieli adjusted values are the conservative candidate gate. The family fails closed if any pair test is unavailable/invalid; partial families are never corrected. A candidate failing BY at the requested q-level is downgraded to NO_TRADE.

**Alternatives considered:** correlation-only screening (rejected as not a cointegration test); hand-coded residual ADF critical values (rejected in favor of the maintained statsmodels implementation); BH-only correction (less conservative under arbitrary dependence); Johansen (deferred because the current API is a two-leg screen); Kalman/dynamic hedge ratios and ML pair ranking (deferred pending point-in-time universes, independent walk-forward validation and calibrated assumptions).

**Why selected:** statsmodels provides a recognized residual-based test implementation and MacKinnon response-surface inference without maintaining critical-value tables. The BY adjustment is a small pure-Python deterministic function and does not add another dependency. Both paths are CPU-only, keyless and bounded by the 60–500-bar pair contract.

**Evidence and limitations:** tests cover a seeded cointegrated fixture and independent random walk, holdout mutation invariance, unavailable/invalid inference fail-closed behavior, known BH/BY adjustment values, monotonicity, duplicate/universe rejection and FDR-driven NO_TRADE. The synthetic p-values are software fixtures, not statistical power/size benchmarks or evidence of profitability. No generalized market benchmark, CPU/RAM measurement, Johansen test, point-in-time universe builder or post-hoc selection-bias correction is claimed. A predefined universe is still required; BY cannot repair data-mined selection, non-stationarity or model misspecification. The strategy remains research_only.

### Pairs fixed-parameter holdout backtest decision — Dec 2, 2026

**Problem:** extend the existing two-leg OLS/AR(1) research diagnostic into an inspectable event-driven simulation without introducing a broker dependency or refitting on holdout observations.

**Selected:** standard-library fixed-beta spread simulation. OLS hedge ratio, residual mean and standard deviation are fitted only on the calibration window. Signals use holdout closes; entries and signal exits fill at the next bar open, with final-bar-close liquidation for an open position. The simulator requires an explicit user assumption that short borrow is available, accepts an annualized borrow-rate input, charges both-leg aggregate fees/slippage on gross pair notional, and reports a marked equity curve and trade-level attribution.

**Alternatives considered:** (1) immediate same-close fills—rejected because they would use the close that generated the signal; (2) a full event/limit-order-book simulator—deferred because there are no venue feeds, queue/latency data or contract-specific borrow/locate sources; (3) dynamic Kalman hedge ratios—deferred pending independent stability and walk-forward validation; (4) statsmodels Engle–Granger/ADF—now used on calibration bars with explicit deterministic-term/lag choices; batch discovery applies BY FDR, while Johansen remains deferred.

**Evidence:** deterministic fixtures assert frozen calibration, next-open timing, two-leg borrow assumptions, fees/slippage, cost-gate abstention, irregular interval rejection and no-order API behavior. These tests establish software contracts only. The separately gated Engle–Granger p-value is a calibration-sample inference result, not a validated forecast or profitability claim. No strategy profitability, predictive validity, runtime benchmark or market validity is claimed. The simulator itself adds no dependency; the formal inference path uses the declared statsmodels dependency.

### ADR — Pairs hedge-ratio stability: split-window OLS sensitivity

- **Problem:** a single calibration-window OLS coefficient can conceal a relationship that changes materially within that same window.
- **Chosen method:** compare OLS beta fitted on the first and second chronological halves of calibration only; compute symmetric relative drift using the mean absolute half-window beta. Never inspect holdout bars for this diagnostic.
- **Decision:** STABLE through 25% drift; CAUTION through 50%; UNSTABLE above 50% or on a sign/zero crossing; fail closed as UNAVAILABLE when either subwindow cannot support OLS. Unstable/unavailable blocks both the diagnostic candidate and paired backtest; caution is disclosed but not automatically blocked.
- **Alternatives considered:** formal Chow/CUSUM/Bai–Perron break tests; rolling-window regression; external statsmodels econometrics dependency; no stability check. Formal structural-break tests remain deferred because their assumptions/critical values and calibration need a separately validated implementation; Engle–Granger cointegration inference is now implemented separately. Rolling fits add more tuning and multiple-look exposure. The no-check option was rejected as it hides obvious coefficient drift.
- **Evidence:** deterministic synthetic regression tests cover stable coefficients, an injected second-half slope shift, NO_TRADE propagation into the paired backtest, and the no-orders contract. CI is the evidence source; no empirical market benchmark is claimed.
- **Resources/cost:** standard-library arithmetic, O(n) in calibration observations, no model weights, GPU, network, provider key or new dependency. Exact runtime is not claimed until CI measurement is attached.
- **Tradeoffs/limitations:** split-window estimates are noisy and sensitive to regime mix, outliers and the selected split. The 25%/50% thresholds are engineering guardrails, not p-values or statistical critical values. This is not a formal structural-break or cointegration test and does not establish profitability.
- **Decision:** **Add** as a conservative research-only precondition; keep pairs registry research_only pending point-in-time universe controls, formal structural-break tests, borrow/market-impact/legging models and independent validation. Calibration-only Engle–Granger inference and batch BY FDR are now separate gates.


### Model taxonomy API — Dec 5

- Added `GET /api/v1/models/taxonomy`, exposing all 32 requested categories with explicit applicability status and rationale.
- The endpoint is a catalogue, not an installation or implementation claim. It separates selected deterministic/retrieval/quantitative families from research candidates, research-only, conditional and not-applicable families.
- Literal `stair`, `STAI` and `EPO` remain unresolved in the returned contract. Equity, IPO and options are not conflated.
- Regression coverage is included in Core Validation and the full Python suite. Exact-head CI must pass before this addition is called verified.


## Dec 9 selector integration — computational family provenance

The `GET /api/v1/trading-intelligence/model-selection` response now includes
`engine_family`, `evidence_level`, and `model_vs_strategy`. These fields
make the distinction machine-readable: an engine family (for example,
statistical forecasting or financial/quantitative pricing) is not a trading
style (for example, momentum, iron condor or pairs). Strategy suitability and
risk gates remain authoritative; model selection cannot authorize an order.

Evidence labels are intentionally conservative:
- `IMPLEMENTED_BASELINE`, `IMPLEMENTED_FAIL_CLOSED_GATE`: an implemented
  deterministic path, not a claim of predictive alpha.
- `IMPLEMENTED_HEURISTIC_NOT_CALIBRATED`: ranking exists but its score is
  not a probability.
- `PARTIAL_BASELINE`, `BASELINE_ONLY`, `RESEARCH_ONLY`: partial or
  experimental capability; do not present as validated.
- `OPTIONAL_PROVIDER_DEPENDENT`, `UNAVAILABLE`: external capacity/source
  is absent unless separately configured and health-checked.

The selector continues to return `NOT_MEASURED` for CPU/RAM/VRAM/latency
until an actual benchmark is recorded. This release adds provenance labels,
not new model performance. The hosted multilingual branch remains unavailable
through the public API until a server-owned provider health/authorization
registry exists.

## Repository-local AI agent skills — Dec 10, 2026

FinAI now has six focused Agent Skills under .github/skills/: quantitative research, backtesting/risk, financial AI/ML, market-data engineering, production engineering, and GitHub workflow. The portable format uses one folder per skill with a SKILL.md file and required name / description frontmatter. The library is intended to give compatible coding agents task-specific, reusable project procedures; it does not fine-tune models, provision tools/providers, or implement the capabilities described in the skills.

A standard-library validator at scripts/validate_agent_skills.py checks frontmatter, directory/name consistency, uniqueness, non-empty content and the 500-line limit. .github/workflows/validate-agent-skills.yml runs this validator when the skill library or validator changes. See docs/AI_AGENT_SKILLS.md for discovery/compatibility notes and use guidance.

The initial skill content codifies existing project boundaries: deterministic-first financial calculations and risk controls; evidence-led model evaluation; time-aware, cost-aware research; trusted server-side market-data validation; keyless/offline fallback; existing Python + FastAPI, React + TypeScript, SQLite/SQL and Windows PowerShell stack; no unapproved live brokerage, paid services, secrets or PR merges. Skills are guidance only; actual implementation, tests, CI and external runtime verification remain separate evidence gates.


### Profile-name compatibility note (Dec 19, 2026)

The model selector accepts both `RECOMMENDED` (user-facing name) and `BALANCED` (existing API/configuration key). Both normalize to the same deterministic-first profile; this is an alias, not a separate policy. The server remains authoritative for hosted-provider availability, and risk/policy controls cannot be bypassed by profile choice. Added unit regressions compare both outputs and verify the hosted language specialist remains unavailable unless server-side availability is explicitly supplied. No hardware benchmark is implied.


## Programming-language architecture audit

The repository-wide file inventory and language-boundary decisions are recorded in [PROGRAMMING_LANGUAGE_ARCHITECTURE_AUDIT.md](PROGRAMMING_LANGUAGE_ARCHITECTURE_AUDIT.md). Python/FastAPI, React/TypeScript and SQLite/SQL remain the selected baseline. Rust is a profiling candidate for isolated computational kernels only; no language rewrite is approved without reproducible benchmark evidence and numerical parity tests. The audit explicitly distinguishes the completed tree inventory from the still-open exhaustive source review and runtime profiling.
