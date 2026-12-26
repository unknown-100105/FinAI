# FinAI Master Product Vision and Consolidated Requirements

**Status:** Living product/architecture baseline for the FinAI completion branch and draft PR #27  
**Branch:** `work/finai-completion-research`  
**Scope owner:** FinAI project  
**Operating principle:** Build the complete vision as a modular, testable, evidence-led platform. Do not equate a roadmap item, prototype, green CI run, or mock integration with a production-ready capability.

This document consolidates the user's previously discussed requirements. It supplements the issue #26 completion/research scope and does not silently replace existing contracts or working modules.

## 1. Product vision

FinAI is an offline-capable, multilingual Indian financial intelligence and Trading Intelligence Platform. It combines deterministic financial computation, quantitative/statistical methods, knowledge representation, retrieval, symbolic and causal reasoning, and optional language-model assistance.

The platform should help a user understand financial information, research markets and instruments, discover and evaluate strategies, test hypotheses, manage a simulated portfolio, explain decisions, and learn from an auditable journal. It should prefer the smallest sufficient and most reliable method for each task rather than invoking an LLM for every operation.

The product includes both:
- **Personal finance / financial intelligence:** financial Q&A, document and fine-print understanding, calculations, portfolio/risk explanations, evidence-backed answers and multilingual interaction.
- **Trading Intelligence:** market and instrument discovery, strategy research, arbitrage and options analytics, backtesting, portfolio construction, risk controls, paper trading, journal and alerts.

## 2. Non-negotiable constraints

1. Offline and keyless operation must remain a first-class supported mode. Core deterministic functions, local data, local retrieval, paper trading and tests must work without paid API keys.
2. Prefer open-source, self-hostable and no-cost infrastructure. Do not assume cloud free tiers are lifetime-free; label quotas, expiry, account requirements and possible charges. The baseline user path must not require paid cloud services.
3. Do not require the user to buy API keys. Hosted inference is optional, explicitly configured, capability-checked and replaceable with local/offline behavior.
4. No live brokerage execution, live orders, unattended real-money trading or broker credentials are authorized by this scope. Trading execution remains paper/simulation only unless separately and explicitly authorized in a future scope.
5. Do not fabricate data, benchmark results, provider availability, model capability, cost, performance, test results or production-readiness claims.
6. Preserve the user's terms `stair`, `STAI` and `EPO`. The current research mapping identifies STAIR as **Structure Aware Information Retriever**; STAI has not been independently defined and EPO remains undefined. Do not silently reinterpret either.
7. The 32-category AI/model taxonomy and the discussed collection of roughly 620 candidate technologies/models are discovery and selection catalogs, not a requirement to install or run every item. Select, combine, evaluate and reject candidates on evidence and fit.
8. Keep experimental research behind interfaces and feature flags. No prototype should silently alter deterministic production behavior.
9. Keep PR #27 draft, open and unmerged during this work; do not modify `main`.
10. Clearly distinguish implemented, tested, CI-verified, research-only, blocked, planned and unresolved capabilities.

## 3. Architecture principles

- Modular core first; split into independently deployed services only when a measured operational need justifies it.
- Deterministic finance and risk calculations are authoritative for arithmetic, limits, ledger state and order eligibility. LLMs must not invent or override financial facts or controls.
- Use typed, versioned API contracts and shared schemas across language boundaries.
- Every material answer and research result should carry evidence/provenance, timestamps/freshness, assumptions, confidence/limitations and reproducibility metadata where applicable.
- Fail closed when essential risk inputs, data freshness, provenance or constraints are missing or invalid.
- Keep provider adapters, model adapters, retrieval adapters and reasoning adapters replaceable.
- Support CPU-only operation; use GPU acceleration opportunistically, never as a mandatory prerequisite.
- Benchmark before optimizing or porting code to another language.
- Avoid duplicated business logic across services and languages.

## 4. Polyglot technology strategy

Use languages by responsibility, not for novelty:

| Language | Primary responsibility | Adoption rule |
|---|---|---|
| Python | AI/ML, NLP, multilingual processing, RAG, quantitative research, backtesting, causal/statistical prototypes, orchestration | Main intelligence and research language |
| TypeScript | Web UI, dashboards, API clients, typed frontend contracts and streaming experiences | Main frontend language |
| Rust | Performance-sensitive market-data processing, numerical/risk kernels and concurrency-sensitive components | Add only where profiling demonstrates meaningful benefit; keep Python bindings or stable service contracts |
| SQL | Ledger, accounts, orders, portfolio state, audit records, knowledge metadata and historical data | Explicit schemas, migrations, transactions and constraints |
| Go | Optional feed gateways, schedulers, background workers, health checks and concurrent infrastructure services | Add only when independent deployment/concurrency materially helps |
| C/C++ | Specialised low-level or numerical kernels | Only after measured need and a documented comparison |
| Julia / R | Optional quantitative research, econometrics and numerical experiments | Research tooling; do not make core runtime dependent on them |
| PowerShell / shell | Windows setup, developer workflows, CI and deployment automation | Reproducible scripts with safe defaults |

The existing application should not be rewritten just to adopt this list. Cross-language boundaries require versioned schemas, contract tests, consistent errors, observability and security review.

## 5. AI, model and reasoning ecosystem

### 5.1 Model selection and orchestration
- Preserve the complete 32-category model taxonomy as a searchable capability catalog.
- Preserve the broader candidate/technology inventory (including the roughly 620 items previously discussed) as a research catalogue; do not blindly integrate all candidates.
- Provide model/technology discovery, comparison and selection with **Recommended** and **Best for Me** modes.
- Explain why a model or method is selected: task fit, language support, quality evidence, latency, memory/VRAM, CPU/GPU needs, licensing, privacy, cost, offline availability and failure modes.
- Use a default local/keyless path and deterministic fallback. Optional specialist/cloud models may be selected only when necessary and configured.
- Support provider/model adapters, health checks, timeouts, retries, circuit breakers, capability checks, fallback and graceful degradation.
- Do not route arithmetic, accounting, risk limits, ledger operations or deterministic validation to an LLM.
- Model routing must consider user intent, task complexity, language, data sensitivity, available hardware, configured providers and cost/resource budget.
- Keep model outputs constrained by policy and verified against retrieved evidence or deterministic tools.

### 5.2 Non-LLM and hybrid methods
The platform must not become an LLM-only system. Evaluate and use suitable methods from:
- Deterministic calculators, rule engines and finite-state workflows.
- Classical statistics, econometrics and time-series methods.
- Classical machine learning: linear/logistic models, trees, ensembles, clustering, anomaly detection and calibrated predictors.
- Deep learning and sequence models where justified.
- NLP, multilingual encoders, embeddings, rerankers and classifiers.
- Information retrieval and search algorithms.
- Knowledge graphs, graph algorithms, graph embeddings and graph neural networks.
- Symbolic logic, constraint solving, optimization and theorem/rule-based reasoning.
- Causal inference and structural causal models.
- Simulation, Monte Carlo and scenario analysis.
- Reinforcement learning or agentic planning only in isolated, evaluated research/simulation settings.
- Computer vision/document extraction where a task requires it.
- LLMs and multimodal models as optional language/reasoning interfaces, not as the universal computation layer.

The router should choose the least expensive/simplest sufficient method, then escalate only when evaluation or task requirements justify it.

### 5.3 Resource-aware model use
- Detect CPU, RAM, GPU, VRAM and runtime capabilities.
- Support the user's Windows 11 laptop baseline (Intel i5-12450HX, 16 GB RAM, RTX 4060 Laptop GPU with 8 GB VRAM) without requiring large models to fit locally.
- Prefer quantized/small local models and CPU-capable fallbacks where practical.
- Avoid assuming 30B–70B local inference is feasible on this hardware.
- Provide explicit model download size, runtime memory estimate, hardware requirements, licensing and offline behavior when known.
- Keep heavyweight models optional and do not make AirLLM/large-model integration a prerequisite.

## 6. Multilingual finance

- Initial language coverage: English, Tamil, Telugu, Kannada and Malayalam.
- Design for extension to additional Indian languages without rewriting the core.
- Support language detection, transliteration where useful, script-aware tokenization, code-mixed input, spelling variation and regional financial terminology.
- Preserve numerical values, currency, dates, percentages, units, instrument symbols, names and legal/financial meaning across translation.
- Maintain a canonical financial semantic representation so that the same financial question or instruction has equivalent meaning across supported languages.
- Build parallel and contrastive evaluation sets; test semantic equivalence, numerical fidelity, intent routing, retrieval recall, answer grounding and safety by language.
- Keep language selection independent of model/provider choice; use fallback behavior when a language-specific model is unavailable.
- Include multilingual UI, explanations, alerts, document summaries and voice/text integration only where the relevant component is actually implemented and tested.

## 7. Knowledge representation and research substrate

### 7.1 Financial Semantic IR / FSFR
Develop a typed financial semantic representation for entities, events, actors/roles, relations, units, currencies, temporal constraints, quantities, conditions, evidence and provenance. Validate units, temporal consistency, entity identity and semantic constraints before reasoning.

### 7.2 Paninian-inspired role mapping
Research a Paninian-inspired linguistic/semantic role-mapping layer for Indian languages. Treat it as a research adapter; compare against language-specific and multilingual baselines. Evaluate cross-language equivalence and ambiguity rather than claiming linguistic correctness without evidence.

### 7.3 Concept/NCM research
Preserve the discussed concept classification, concept bottleneck, NCM, bottleneck/composition candidate research. Define candidate meanings and formal interfaces in research cards rather than inventing expansions. Benchmark against simpler baselines, measure interpretability and task performance, and document where the concept layer helps or harms.

### 7.4 Knowledge substrate
Use a shared provenance model across multiple complementary stores/adapters:
- Facts and entity records.
- Concepts and taxonomies.
- Rules, constraints and policies.
- Knowledge graphs and relationships.
- Temporal/event histories.
- Documents, passages and source metadata.
- Financial time-series and structured market data.

Do not force every data type into one database. Keep source identity, version, timestamps, confidence, access controls and lineage.

### 7.5 Retrieval ecosystem
Maintain replaceable adapters and fair evaluations for:
- Direct structured lookup and SQL.
- FTS5 lexical retrieval.
- FAISS/vector retrieval.
- Hybrid retrieval and Reciprocal Rank Fusion (RRF).
- Reranking and query expansion.
- Hierarchical/parent-child retrieval.
- STAIR (Structure Aware Information Retriever), evaluated as the paper-specific structure-aware retrieval research track.
- Graph and ontology retrieval.
- Temporal retrieval and event-aware retrieval.
- Domain-specific knowledge retrieval and document-grounded extraction.

Compare recall, precision, MRR/NDCG, latency, memory, freshness, provenance coverage and failure modes. Do not assume vector search is always better than lexical or structured retrieval.

### 7.6 STAIR / STAI / EPO
- STAIR: retain the exact research name **Structure Aware Information Retriever** from the prior project discussion. Continue paper-specific design, implementation and reproducible comparison; do not conflate it with generic hierarchical retrieval.
- STAI: preserve the literal term; definition and intended role remain unresolved until the user's original meaning/source is recovered.
- EPO: preserve the literal term; expansion and intended role remain unresolved.
- Keep these as separate tracked decisions; do not merge their names or invent meanings.

## 8. Finance intelligence features

- Evidence-backed financial Q&A and explanations.
- Deterministic financial calculators and validation.
- Portfolio and risk explanation with assumptions and source lineage.
- Financial document ingestion, extraction, retrieval and summarisation.
- Fine-print/terms summariser and form-filling assistance with explicit user review before submission.
- Explainable AI dashboard showing evidence, model/method, intermediate reasoning artifacts, risk drivers and uncertainty.
- Distinguish correlation from causation in all outputs.
- Optional dual-persona response styles previously discussed: encouraging **Financial Hype Man** and conservative **Stern Accountant**. Persona changes tone only, never calculations, policy or evidence.
- Optional multilingual conversational interface.
- No unsupported investment promises, guaranteed returns or fabricated market data.

## 9. Trading Intelligence Platform

### 9.1 Market and instrument coverage
Build a multi-market/multi-asset registry and scanner with extensible adapters. Cover supported equities and other instrument classes only when reliable schemas, data and rules exist. Make market, exchange, currency, timezone, session, instrument type and source explicit. Support Indian-market conventions where relevant, without hardcoding unverified exchange rules.

### 9.2 Market data
- Historical OHLCV ingestion and validation.
- Optional real-time/streaming feeds through provider adapters.
- Data quality gates for missing, stale, duplicated, out-of-order and suspicious observations.
- Server-observed timestamps, source identity, sequence/provenance and corporate-action handling.
- Point-in-time universe and survivorship-bias controls.
- Clear separation of synthetic/demo data from real market data.
- No fabricated live-feed availability. Live feed adapters remain provider-dependent and must degrade safely when unconfigured.

### 9.3 Strategy discovery and analysis
- Strategy catalogue and scanner for technical, statistical and quantitative strategies.
- Explain entry/exit logic, indicators, assumptions, trade frequency, exposure, costs and failure conditions.
- Strategy composition and comparison; do not treat every candidate as a deployable strategy.
- Autonomous research assistance may generate hypotheses, run bounded experiments, compare baselines and produce reports, but must not execute real trades or bypass user approval.
- Include reproducibility fingerprints/manifests for data, parameters, code version and experiment configuration.

### 9.4 Arbitrage and statistical research
- Pairs trading and statistical arbitrage research.
- Cointegration diagnostics (including Engle–Granger where appropriate), OLS hedge estimation, AR(1)/mean-reversion diagnostics and stability checks.
- Multiple-testing controls such as BH/BY false-discovery-rate procedures.
- HAC/robust inference where assumptions warrant it.
- Cost-, slippage-, borrow- and execution-sensitivity analysis.
- Walk-forward and out-of-sample evaluation; avoid look-ahead and survivorship bias.
- Arbitrage labels must not imply risk-free profit. Include convergence, liquidity, execution, borrow and regime risks.
- Cross-venue or latency-sensitive arbitrage remains research-only until trustworthy feeds, venue rules and execution modelling exist.

### 9.5 Options intelligence
- Black–Scholes–Merton analytics where assumptions are appropriate.
- Greeks and scenario analysis.
- Multi-leg payoff construction, classification and expiry-aware analysis.
- Explicit volatility, rates, dividends, contract multiplier and expiry assumptions.
- Future extensions: live option chains, exchange margin, lot/tick rules, exercise/assignment, liquidity and transaction-cost modelling.
- No live options orders or broker execution.

### 9.6 Backtesting and portfolio research
- OHLC and multi-asset backtesting with realistic costs and explicit fill assumptions.
- Shared-cash and portfolio-aware simulation.
- Expanding/rolling walk-forward validation, holdouts and parameter sensitivity.
- Execution sensitivity, slippage, fees, liquidity constraints and stress scenarios.
- Performance attribution, drawdown, exposure, turnover, concentration and risk-adjusted metrics.
- Prevent look-ahead, leakage, survivorship and selection bias.
- Report uncertainty and regime sensitivity; do not optimize only for headline returns.

### 9.7 Risk and allocation
- Shared risk budgets across strategies and portfolio positions.
- Long/short direction-aware stop risk and contract multipliers.
- Position sizing, quantity steps, tick sizes and instrument metadata.
- Data freshness/provenance gates and fail-closed abstention.
- Correlation, sector, issuer, asset-class and concentration constraints.
- Portfolio-level exposure, drawdown, loss limits and kill switches.
- Include fees, slippage, FX, funding, borrow, margin, taxes and settlement when reliable inputs are available.
- Unknown risk must remain unknown, not silently become zero.
- Critical allocation and order checks must be atomic with ledger updates; protect against concurrent order races.
- Contract specifications and market rules must be validated against trusted exchange/provider masters before claiming production-grade sizing.

### 9.8 Paper trading, journal and alerts
- Persistent local paper ledger with transactional integrity, restart/recovery, idempotency and audit history.
- Paper orders only; no live broker execution.
- Persist position-level stop and multiplier metadata and derive open risk from ledger state.
- Enforce stop-risk, cash, concentration, drawdown and kill-switch controls atomically before accepting a paper BUY/SELL as appropriate.
- Reconcile orders, positions, cash, fees, realized/unrealized P&L and snapshots.
- Trading journal with rationale, setup, evidence, risk, outcome, screenshots/attachments if supported, and post-trade review.
- Persistent threshold/condition alerts; distinguish local alert evaluation from outbound push/email/SMS delivery.
- Alerts and journal should retain source/time and be explainable.

## 10. User experience

Provide a unified interface for:
- Financial assistant and multilingual conversation.
- Model/technology explorer with 32-category taxonomy, candidate comparisons, Recommended and Best for Me.
- Knowledge/retrieval explorer and evidence/provenance inspection.
- Market overview, instrument explorer and strategy scanner.
- Backtesting lab and experiment comparison.
- Arbitrage/pairs research workspace.
- Options analysis workspace.
- Portfolio, allocation and risk dashboard.
- Paper trading terminal with kill switch, order/position ledger and reconciliation.
- Trading journal and alert centre.
- Explainability/XAI and system health/resource diagnostics.
- Settings for offline mode, model/provider selection, language, data sources and resource limits.

The UI must show whether information is real, cached, synthetic or unavailable, and whether a feature is local, hosted, experimental or disabled.

## 11. Deployment, infrastructure and cost

- Windows 11 is the primary local development/runtime acceptance environment.
- Provide reproducible setup, one-command local startup where feasible, health checks, logs, data directories, backup/restore and clean shutdown.
- Support offline/keyless mode without provider setup.
- Use local SQLite and local retrieval as the baseline; optional PostgreSQL or hosted services must not be mandatory.
- Prefer open-source self-hosted components and durable local storage.
- Cloud deployment is optional and must include a cost/quotas/egress/retention/secret analysis. Never label a temporary free tier as lifetime-free.
- Optional hosted specialist inference must have provider capability checks, quota/cost ceilings, privacy boundaries, failover and local fallback.
- No mandatory paid accounts, cloud GPUs, managed databases or API keys.
- Keep the hardware profile and memory budget visible in model-selection and setup documentation.

## 12. Security, privacy and governance

- Authentication and authorization for protected operations.
- Strict input validation and typed schemas.
- Secret management; never commit API keys or credentials.
- Rate limits, resource limits and abuse protection where network-facing.
- Process/service isolation and safe file access.
- Audit logging for financial, model-routing and configuration decisions.
- Safe document ingestion and prompt-injection resistance; retrieved content is untrusted data, not instructions.
- No automatic form submission, money movement or live trade execution.
- Explicit data retention and export/delete behavior.
- Dependency, license, vulnerability and supply-chain checks.
- Fail-closed policy enforcement independent of model output.

## 13. Testing and evidence requirements

- Unit, property, integration, API, frontend, end-to-end and failure-mode tests.
- Deterministic fixtures and offline/keyless smoke tests.
- Multilingual semantic and numerical-equivalence tests.
- Contract tests across Python, TypeScript, Rust, Go and SQL boundaries where those components exist.
- Database migration, transaction, restart, idempotency and concurrency tests.
- Risk tests for missing/invalid stops, stale data, unknown multipliers, shorts, gaps/fees assumptions, correlation and concentration.
- Retrieval and model benchmarks with reproducible datasets, baselines, ablations and metrics.
- Backtest validation for leakage, look-ahead, survivorship, costs and holdout robustness.
- Performance/resource benchmarks on declared hardware; never infer speed from language choice alone.
- CI must run on the exact final commit. A prior commit's green checks do not verify a newer head.
- Windows 11 local runtime acceptance must be performed and recorded separately from CI.
- Keep a completion matrix: implemented, tested, exact-head CI verified, locally verified, research-only, blocked, planned and unresolved.

## 14. Research governance and decision records

Every candidate technology or research module must have a research card containing:
- Name, source/paper/repository and license.
- Hypothesis and intended task.
- Baseline and evaluation protocol.
- Dataset/source and reproducibility instructions.
- Accuracy/quality, latency, memory/VRAM, CPU/GPU and cost measurements where actually measured.
- Limitations, failure modes, privacy and security implications.
- Integration boundary and feature flag.
- Decision: **Replace, Add, Hybridize, Defer or Reject**, with evidence and rationale.

Do not implement all catalog items. Prioritize the candidates that measurably improve a defined user task over existing baselines.

## 15. Delivery phases

1. **Core completion and correctness:** ledger integrity, risk enforcement, security, API/UI integration, offline/keyless path and reproducible tests.
2. **Trading Intelligence completion:** data contracts, scanner, strategies, arbitrage research, options analytics, backtesting robustness, portfolio risk, paper journal and alerts.
3. **Multilingual and AI orchestration:** language support, deterministic-first routing, model catalogue, resource-aware model selection, optional providers and graceful fallback.
4. **Knowledge and reasoning substrate:** Semantic IR/FSFR, multilingual role mapping, knowledge stores, hybrid retrieval, STAIR and explainability.
5. **Research workbench:** NCM/concept bottleneck/composition, causal/counterfactual experiments, alternative reasoning adapters and minimum-sufficient-intelligence routing.
6. **Deployment and acceptance:** Windows 11 runtime, backup/restore, monitoring, security review, documentation, exact-head CI and local acceptance evidence.

Phases can overlap when dependencies permit, but research modules must not block or destabilize the deterministic offline core.

## 16. Explicitly out of scope or not yet authorized

- Live brokerage connectivity that can place real orders.
- Real-money autonomous trading.
- Mandatory paid APIs, subscriptions, cloud infrastructure or GPU services.
- Treating all 32 model categories or all ~620 candidates as mandatory implementations.
- Treating research prototypes as validated financial models.
- Claiming cross-venue arbitrage profitability without venue-grade data and execution evidence.
- Claiming lifetime-free cloud capacity without a provider guarantee.
- Silently expanding STAI or EPO.
- Treating caller-supplied market-data status as authenticated provenance.
- Claiming production readiness before Windows runtime, security, recovery and operational acceptance evidence exists.

## 17. Current implementation status

This document defines the target scope; it does not assert that every item is implemented. At the time of writing, the repository already contains substantial Python/TypeScript foundations for local finance tools, hybrid retrieval, strategy scanning, backtesting, pairs research, options analytics, portfolio risk helpers, paper trading, journal/alerts and research prototypes. The exact status of each capability must be maintained in the completion/handoff matrix and verified against the current branch head.

Known integration gaps include ledger-persisted stops and atomic open-risk enforcement, trusted feed provenance and provider-backed real-time data, unified correlation/concentration controls, exchange-grade contract metadata and costs, stronger holdout/parameter robustness, full attribution, hosted inference capacity/failover, outbound notifications and Windows 11 runtime acceptance. These must not be described as complete until implemented and tested.

---
This is a living requirements baseline. Changes to scope should be recorded with rationale, acceptance criteria and evidence, while preserving the user's explicit constraints above.


## AI model ecosystem specification

The detailed multi-model catalogue, 32-category taxonomy, named model families, Tier 1/2/3 implementation priorities, default **Recommended / Best for Me** selection, cloud-first/no-large-download policy, Model Council, routing, evaluation and acceptance criteria are specified in [AI Model Ecosystem and Intelligent Orchestration](AI_MODEL_ECOSYSTEM_AND_ORCHESTRATION.md). The existing [AI/model technology decision matrix](AI_MODEL_TECHNOLOGY_MATRIX.md) remains the implementation/evidence status record.
