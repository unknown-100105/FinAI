# FinAI Final Repository Completion Audit (Snapshot)

**Audit date:** 2026-12-27  
**Audited branch:** `work/finai-completion-research`  
**Original baseline source head:** `84b325028c3e378bd26c6f06b1ae7b090f9f885c`  
**Latest verified source head (2026-12-27):** `65af62da8722e84b1c3613e07933bd9970611a9f`  
**PR:** #27, draft/open/unmerged; base `main`  
**Scope references:** Issue #26, `docs/AI_MODEL_ECOSYSTEM_AND_ORCHESTRATION.md`, `docs/AI_MODEL_TECHNOLOGY_MATRIX.md`, `docs/FINAI_MASTER_PRODUCT_VISION.md`, `docs/FINAI_SCOPE_HANDOFF_MATRIX.md`.

## Audit method and confidence

The recursive Git tree at the audited head contains 660 entries and is not truncated. The repository inventory was enumerated, and the audit inspected the product/model architecture specifications, model-selection documentation, model registry, task selector, model gateway, specialist gateway, device policy, local OpenAI-compatible adapter, embedding adapter, model explorer UI, relevant API modules and associated tests, research directories, trading-intelligence modules, and the issue/PR state.

This is a repository-level architecture and evidence audit, not a claim that every line of all 660 entries was manually reviewed. CI results establish only the contracts exercised by those workflows. No local Windows runtime, external hosted inference, live market feed, broker connection, trading profitability or full exchange-rule correctness is claimed.

### Status definitions

- **Implemented + CI:** source and regression coverage exist; exact audited-head CI passed.
- **Implemented; runtime/coverage gap:** code exists but an end-to-end or external runtime condition remains unverified.
- **Research/prototype:** isolated or assumption-driven work; not a production capability.
- **Catalog/specification only:** documented candidate or design; no integrated implementation evidence.
- **Pending:** not found as an integrated, validated capability in the audited tree.
- **Blocked externally:** needs credentials, licensed data, provider capacity, venue metadata or user-machine validation.

## 1. Repository baseline and CI

- [x] Branch head recorded: `84b325028c3e378bd26c6f06b1ae7b090f9f885c`.
- [x] Recursive tree enumerated: 660 entries, `truncated=false`.
- [x] Issue #26 scope and acceptance criteria reviewed.
- [x] PR #27 reviewed: draft, open, unmerged, base `main`.
- [x] Exact-head push workflows: Core Validation, Full Python Regression, Knowledge Substrate Research — all completed successfully.
- [x] Exact-head pull-request workflows: Core Validation, Full Python Regression, Knowledge Substrate Research, Concept Bottleneck Research, Agent Skills Validation, Research Schema Checks — all completed successfully.
- [ ] Re-run exact-head CI after this audit document is committed; the document commit will be a new head.
- [ ] Run the full suite on a clean Windows 11 user machine and verify interactive backend/frontend startup.
- [ ] Independent security review and release sign-off.
- [ ] Update PR description after new audit commit and attach exact-head evidence; keep PR draft/unmerged pending review.

**CI boundary:** six exact-head workflow results above passed for the audited source head. No local test run is claimed. These workflows do not establish live data, hosted inference, broker, Windows desktop, performance or profitability guarantees.

## 2. Adaptive Model Intelligence and Orchestration (AMIO)

**AMIO is the proposed name for the unified FinAI model-selection and orchestration subsystem.** It is not a claim that a complete subsystem with this name already exists. The current repository has meaningful foundations: model registry, task-aware selector, model gateway, specialist gateway, provider resilience, local model adapter, device policy, API endpoints and Model Technology Explorer.

### 2.1 AMIO architecture and policy

- [x] Deterministic-first selection policy documented and implemented for supported tasks.
- [x] Separate computational model/engine families from trading strategy identifiers.
- [x] Recommended / Best for Me default represented (RECOMMENDED normalizes to BALANCED in the primary selector).
- [x] Fast, Research and Offline profiles represented in selector/runtime UI.
- [x] Model taxonomy API and Model Technology Explorer exist.
- [x] Selection rationale, alternatives, limitations and NOT_MEASURED resource fields exist in the primary selector contract.
- [~] Added `finai_intelligence.amio.AMIO` as a deterministic-first facade over the authoritative `finai_intelligence.model_selection` selector and injected `ProviderPool`; regression tests cover keyless fallback, remote-only explanation invocation, risk-engine isolation, open-circuit eligibility and honest health metadata. This is an initial AMIO integration boundary, not yet a fully wired application-wide singleton/API runtime.\n- [ ] Consolidate the remaining legacy `llm.task_model_selector` and API selector surfaces behind the AMIO contract; remove duplicated policy only after compatibility migration tests.
- [~] Added an explicit 31-entry model-family catalogue to the model taxonomy API, separately marking LLM, SLM, VLM, MLLM, LRM, MoE, embeddings, rerankers, SSM/Mamba, GNN, SCM, RL, multi-agent, world models, vision and speech. The entries state evidence/status and do not imply runtime availability.\n- [ ] Make AMIO select concrete model IDs/adapters where appropriate, not only broad engine-family labels.
- [ ] Implement a capability/constraint registry with modality, language, context, structured output, tool use, quantization, license, provider, hardware, data residency and supported task metadata.
- [ ] Implement policy-weighted multi-objective ranking using task-specific validated accuracy, calibration, latency, throughput, cost, privacy, licensing, provider health and hardware fit.
- [ ] Add hard eligibility gates before scoring; an unsafe/incompatible model must never win on aggregate score.
- [ ] Implement task complexity/risk classification and explicit no-model-needed decisions.
- [ ] Implement optional critic/model-council selection for high-impact tasks with independence and disagreement handling.
- [ ] Implement model output reconciliation with deterministic values, retrieved evidence and provenance.
- [ ] Add calibrated abstention/uncertainty and escalation policy; do not equate model confidence with financial probability or alpha.
- [ ] Record immutable, inspectable selection traces: task, profile, candidates, exclusions, selected model/engine, provider, version, evidence, costs, timings and fallback path.
- [ ] Implement user-visible manual override and explain why a choice is allowed or blocked.
- [ ] Add task-specific routing, selection, fallback, concurrency, stale capability and adversarial-input tests.

### 2.2 Model families: full catalogue and implementation status

The 32-category taxonomy is a reference and evaluation catalogue, not a requirement to install every family. The roughly 620+ candidate inventory is mentioned in specifications, but no complete, versioned 620-candidate inventory file was found in the audited tree. Do not claim it is complete or implemented.

| Family / concept discussed | Repository evidence | Audit status / next action |
|---|---|---|
| LLM | Model registry, model gateway, Sarvam and rLLM adapters; provider resilience primitive | **Partial.** Provider configuration/health and end-to-end inference not established. |
| SLM | Family named in ecosystem specification; no explicit complete SLM candidate inventory or benchmark | **Catalog/spec.** Add concrete versioned candidates and evaluate resource/quality. |
| VLM | Named in specification | **Catalog/spec.** No end-to-end vision input pipeline established. |
| MLLM | Named in specification | **Catalog/spec.** No end-to-end multimodal orchestration established. |
| LRM / reasoning models | Reasoning family and Fin-R1 candidate in registry/spec | **Partial/catalog.** Candidate is not evidence of runtime integration or benchmark. |
| MoE | Named in specification | **Catalog/spec.** No integrated MoE runtime evidence. |
| Domain/finance LLM | Sarvam, Fin-R1, rLLM-FinQA candidates | **Partial.** Registry and adapter foundations; validate exact model availability, licence, weights, provider, training and task benchmarks. |
| Multilingual LLM | Five-language baseline and routing; Sarvam registry entry | **Partial.** End-to-end language-wise quality and hosted runtime not verified. |
| Code LLM | Developer tooling and code model category discussed | **Catalog/spec.** Not a FinAI runtime requirement; keep developer tools separate. |
| Encoder-only models (BERT-family) | Mentioned in model ecosystem specification | **Catalog/spec.** No production classifier/retrieval model benchmark shown. |
| Encoder-decoder (T5/FLAN-T5) | Mentioned as candidate | **Catalog/spec.** No integrated task adapter evidence. |
| Embedding model | Qwen3-Embedding-0.6B adapter and registry entry; FAISS/RAG | **Implemented foundation.** Model is disabled in registry; local download/runtime and production retrieval usage need explicit validation. |
| Reranker | Qwen3-Reranker-0.6B registry entry and specialist gateway interface | **Partial.** Candidate disabled; concrete reranker adapter and measured gain not established. |
| Transformer | Catalogued architecture | **Catalog/spec.** No blanket transformer deployment required. |
| SSM / Mamba | Discussed as sequence architecture candidate | **Research/catalog.** No integrated model. |
| RNN / LSTM / GRU / CNN / MLP | Catalogued candidate architectures | **Research/catalog.** No validated finance prediction promotion. |
| Classical ML | RF, SVM, XGBoost, LightGBM, CatBoost and linear models in technology specification | **Candidate only.** No comprehensive leakage-safe candidate benchmark or production predictor evidence. |
| Time-series/statistical | Realized volatility, EWMA, pair cointegration/statistical baselines and chronological evaluation exist | **Partial.** ARIMA/SARIMA/GARCH and deep forecasting candidates not integrated/benchmarked as predictors. |
| Foundation time-series models | N-BEATS, N-HiTS, TFT, PatchTST, Chronos and TimeGPT catalogued | **Catalog/spec.** Version/licence/provider/cost and benchmark decisions pending. |
| Graph/GNN | Causal/portfolio graph research foundations; GCN/GAT/GraphSAGE/TGN/TGAT candidates | **Research.** No validated production GNN forecast or systemic-risk model. |
| Causal AI / SCM | Causal/counterfactual research, cyclic propagation/sensitivity and provenance | **Research/prototype.** Assumption-driven graphs are not causal discovery or identified causal effects. |
| Bayesian/probabilistic | Catalogued | **Research/candidate.** Calibrated probabilistic forecasting not established. |
| RL / DQN / PPO / SAC / bandits | Catalogued as controlled research only | **Research/catalog.** No live trading authority; offline policy evaluation and simulator required. |
| Multi-agent / multi-agent RL | SwarmTrade and multi-agent trading discussed; existing logical agent foundations not fully evidenced in audited source inventory | **Pending/research.** No verified 300–500 agent coordinated platform. |
| Anomaly/fraud | Robust statistical anomaly baseline in selector | **Partial baseline.** No labelled production fraud detector or ML benchmark. |
| Clustering/unsupervised | Catalogued | **Research/candidate.** Regime clusters need stability and utility tests. |
| Generative AI | Optional response generation / model gateway | **Partial.** No basis for using generation as financial source of truth. |
| Computer vision | Catalogued | **Pending.** Chart-image/OCR/document vision workflow not established end-to-end. |
| Speech/audio | Catalogued | **Out of core scope unless voice assistant is explicitly prioritized.** No integrated speech subsystem established. |
| Multimodal | Masked-modality encoder research discussed | **Research.** No complete production multimodal ingestion/validation pipeline. |
| Memory/knowledge | FTS5, FAISS, knowledge substrate, provenance, temporal metadata | **Partial/implemented foundations.** Shared fact/concept/rule/graph/document substrate still research. |
| Optimization/search | Portfolio and constrained optimization foundations | **Partial.** Independent feasibility and performance validation still required. |
| Symbolic/logic | Deterministic policies, validation and risk gates | **Implemented foundation.** Coverage/security review required. |
| Decision intelligence | Suitability, abstention, risk-budget and model selector | **Partial/implemented.** Validate end-to-end decisions and trace. |
| Game theory | Discussed as model family | **Research/catalog.** Not required for v1. |
| Digital twin/simulation | Backtesting and stress scenarios | **Partial.** Assumption-driven simulation; not a calibrated digital twin of markets. |
| Financial/quantitative models | Finance engines, risk, volatility, cointegration, options, backtesting | **Partial/implemented.** Broader model comparison and external reference validation required. |
| Bio-inspired models | Taxonomy reference only | **Out of core scope unless a measurable use case is accepted.** |
| Self-learning/adaptive AI | Adaptive selection discussed | **Research/pending.** No autonomous self-modification in production. |
| Meta-intelligence | AMIO concept and orchestration specification | **Design/pending.** AMIO implementation and evidence gates required. |
| Non-model intelligence engines | Deterministic arithmetic, rules, SQL, retrieval and optimization | **Implemented foundations.** Remain authoritative for calculations and risk. |
| World models | User explicitly discussed world models for market/systemic scenarios | **Not established.** No learned environment model, transition/dynamics model or validated counterfactual world simulator found; keep as research track. |

### 2.3 Named model candidates and registry facts

Current `llm/model_registry.py` contains seven entries:
- `sarvam-1` — registry-enabled.
- `fin-r1` — registered, disabled.
- `rllm-finqa-4b` — registry-enabled.
- `qwen3-embedding-0.6b` — registered, disabled.
- `qwen3-reranker-0.6b` — registered, disabled.
- `qwen-candidate` — placeholder candidate, disabled.
- `gemma-candidate` — placeholder candidate, disabled.

The gateway has adapter registration, but registry-enabled does not prove a provider is configured, model weights are available, the model loads, or inference works. The specialist gateway defines embedding/reranker interfaces; a candidate registry entry is not a tested adapter. Candidate names from specifications include Qwen, Llama, Mistral, Gemma, DeepSeek, Phi, T5/FLAN-T5, BERT-family and Sarvam. Pin exact model IDs/revisions, licence and provider terms before selection.

- [ ] Replace generic Qwen/Gemma placeholders with versioned candidate records or explicitly label them placeholders.
- [ ] Verify Sarvam and rLLM adapters, model versions, source/licence, weights, prompts, response schemas and task quality.
- [ ] Resolve whether registry `enabled` means selectable, adapter-registered, loadable or provider-healthy; use separate status fields.
- [ ] Verify model availability and resource requirements without downloading large weights by default.
- [ ] Build a versioned candidate inventory; do not claim 620+ entries until the file and count are verifiable.

### 2.4 Profiles and hardware policy

- [x] Recommended / Best for Me default policy exists.
- [x] Fast, Research and Offline selector profiles exist.
- [ ] Balanced alias/Recommended naming unified across all selector APIs and UI.
- [ ] Profile controls persisted per user/session and exposed consistently in UI.
- [ ] Explicit cloud-preferred/local-preferred/local-only modes.
- [ ] Explicit zero-cost / capped-budget / approval-before-paid controls.
- [ ] Resource-aware model selection based on measured RAM/VRAM/CPU and concurrency, not static laptop assumptions.
- [ ] Model download size, licence, disk/RAM/VRAM requirements and user confirmation before local installation.
- [ ] Verify local model probe is loopback-only and does not imply model weights are installed or model output is correct.
- [ ] Test Windows 11 / i5-12450HX / 16 GB RAM / RTX 4060 8 GB VRAM profile with measured peak resource/latency data.

### 2.5 Provider, online inference and local inference

- [x] Injectable provider pool with failover, circuit breakers, retry-safe policy, bounded JSON request/response and process-local telemetry exists.
- [x] Optional loopback-only OpenAI-compatible local adapter exists.
- [x] No client-side model weights are downloaded by the model-selection API.
- [ ] Add real transport adapters with connect/read timeout, bounded streaming, retry/backoff, quotas, auth, TLS, endpoint allowlists and redacted telemetry.
- [ ] Add secure operator-managed secrets; never expose provider credentials to browser.
- [ ] Add real provider health checks and distinguish configured, reachable, authenticated, quota-available and model-ready states.
- [ ] Add provider contract tests with mocks and explicitly authorized live smoke tests.
- [ ] Add distributed provider state only if multi-process deployment is adopted.
- [ ] Verify no prompt/evidence data leaks across endpoints or redirects.
- [ ] Maintain a keyless deterministic/local-retrieval mode when no provider exists.
- [ ] Do not promise lifetime-free hosted inference or live market feeds.

## 3. RAG, retrieval and knowledge substrate

- [x] FTS5 lexical retrieval and rebuild utility.
- [x] FAISS/embedding retrieval foundation and hybrid/RRF retrieval.
- [x] Temporal metadata/provenance foundations.
- [x] Research knowledge-substrate package: provenance, SQLite store, temporal validity and claim checking.
- [x] Semantic IR and Paninian-role prototype with tests.
- [x] STAIR research package with schema, retriever, benchmark and tests.
- [x] MSI research router package and tests.
- [ ] Benchmark all retrieval adapters on one fixed, versioned gold set: FTS5, FAISS, hybrid/RRF, hierarchy/STAIR, graph, direct lookup, ontology and temporal.
- [ ] Record Recall@k, Precision@k, MRR/nDCG, latency, memory, cost and failure/abstention.
- [ ] Validate source freshness, authority, citation coverage, chunking, deduplication, multilingual/code-switching and prompt-injection resistance.
- [ ] Complete FSFR semantic role, units, temporal constraints and validation benchmarks.
- [ ] Complete NCM/concept bottleneck baseline comparisons and research cards.
- [ ] Prove shared provenance across fact, concept, rule, graph, temporal and document stores.
- [ ] Preserve STAIR vs STAI terminology separately until paper/source evidence resolves the naming; do not conflate generic hierarchy with paper-specific STAIR.

## 4. Research architecture and innovation

- [x] Research namespace and feature-flagged cyclic stress API/UI.
- [x] Cyclic propagation/sensitivity and reverse-stress research modules.
- [x] Semantic IR / Paninian role mapping prototype.
- [x] Concept/NCM research package and workflow.
- [x] Knowledge substrate prototype and workflow.
- [x] STAIR research prototype and tests.
- [x] Minimum-sufficient-intelligence (MSI) research router.
- [ ] Complete benchmark suite, baselines, ablations and resource/cost/latency reports for every research module.
- [ ] Complete research cards: paper/code/source, hypothesis, assumptions, limitations, resources, reproducibility, outcomes and Replace/Add/Hybridize/Defer/Reject decision.
- [ ] Validate causal identification assumptions and distinguish propagation sensitivity from causal discovery.
- [ ] Validate causal backpropagation gate hypothesis; do not claim patentability without prior-art and legal review.
- [ ] Validate multimodal causal GNN and dynamic systemic-risk claims against simpler graph/statistical baselines.
- [ ] Define and evaluate world-model research separately: environment state, transition/dynamics, action/intervention, uncertainty, calibration and held-out scenario tests.
- [ ] Complete v2 architecture decision report and research atlas.

## 5. Financial and trading intelligence

### 5.1 Market and strategy capabilities

- [x] Instrument/market taxonomy, strategy catalogue, scanner, options payoff/Greeks, IPO diligence, pairs/stat-arb research, order-book depth and arbitrage abstention foundations.
- [x] Strategy suitability and deterministic risk gates.
- [ ] Verify each supported market/asset class and strategy with complete data, contract and execution metadata.
- [ ] Complete long-term, intraday, swing, momentum, trend, mean-reversion, breakout, pairs/stat-arb, market-neutral, hedge, event-driven and IPO workflows.
- [ ] Add and validate flash-loan arbitrage as simulation/research only, including gas, pool fees, slippage, revert risk and atomicity assumptions.
- [ ] Add full multi-leg options strategies and payoff/Greeks/margin/expiry/settlement tests.
- [ ] Candlestick intelligence: anatomy, single/multi-candle patterns, volume/context, multi-timeframe interpretation, false-positive tests, visual explanations and chronological backtests.
- [ ] Ensure no strategy is promoted on in-sample results alone; report costs, slippage, turnover, liquidity, drawdown and abstention.
- [ ] Add authenticated news/event source before enabling event-driven claims.

### 5.2 Backtesting and quantitative validity

- [x] Supplied-OHLC backtest with next-open execution convention, costs, estimated slippage, trade history, equity curve and chronology tests.
- [x] Walk-forward diagnostics, shared-cash/multi-asset research and execution sensitivity.
- [ ] Full portfolio execution realism: market impact, queue/partial fills, latency, funding, borrow, corporate actions, taxes and venue-specific rules.
- [ ] Point-in-time survivorship-safe universe and corporate-action-adjusted data.
- [ ] Strategy-wide untouched holdout, multiple-testing control, parameter stability and out-of-sample robustness.
- [ ] Independently validate calculations against trusted financial reference cases.
- [ ] No profitability, alpha or predictive-performance claims without reproducible evidence.

### 5.3 Portfolio, risk and paper trading

- [x] Portfolio analysis/rebalancing/stress/correlation foundations.
- [x] Paper ledger, persistence, idempotency, risk limits, stop-risk and drawdown kill switch.
- [x] Paper journal, alerts, attribution and backup export foundations.
- [ ] Verify clean restart, recovery, ledger reconciliation, export integrity and operational kill-switch behavior.
- [ ] Exchange-verified margin, contract, lot-size, tick-size, expiry, settlement, borrow/funding and tax metadata.
- [ ] Authenticate quote timestamps and source identity; caller-supplied timestamps are not proof of freshness.
- [ ] Make stop semantics explicit: local paper metadata are not broker-side stop orders.
- [ ] Live brokerage execution remains disabled until separately authorized and compliance/security reviewed.

### 5.4 SwarmTrade / multi-agent trading

- [ ] Implement SwarmTrade as a separately bounded subsystem.
- [ ] Support 300–500 logical specialist agents as a scalable design target, not 500 heavyweight processes.
- [ ] Define agent roles for markets, strategies, data validation, risk, news, portfolio and execution simulation.
- [ ] Shared state, provenance, message schema, timeouts, resource limits and deterministic replay.
- [ ] Bull/bear/neutral independent hypotheses, evidence-weighted consensus and disagreement resolution.
- [ ] Agent reputation/performance tracking with leakage-safe evaluation.
- [ ] Portfolio coordinator and central deterministic risk veto.
- [ ] Agent isolation, prompt-injection controls, adversarial tests and resource quotas.
- [ ] Simulated/paper-only execution; no agent can independently enable live brokerage.
- [ ] Benchmark agent count, throughput, latency, cost and failure recovery on target hardware.

## 6. Frontend and product experience

- [x] React/TypeScript/Vite frontend and Model Technology Explorer.
- [x] Model taxonomy, task selection and profile presentation foundations.
- [x] Trading intelligence, scanner, pairs, portfolio, paper risk, alerts and research panels exist.
- [ ] Complete AMIO control surface: profile, inference mode, budget, provider policy, model override and selection explanation.
- [ ] Distinguish catalogue, installed, configured, reachable, enabled and benchmark-validated models in UI.
- [ ] Complete unified market overview, strategy lab, candlestick lab, options lab, arbitrage monitor, backtest, portfolio/risk, paper trading, journal, alerts and learning/explanation workspaces.
- [ ] Verify responsive layout, accessibility, error states, empty states and keyboard interaction.
- [ ] Complete frontend/backend end-to-end tests and Windows runtime walkthrough.

## 7. Security, operations and deployment

- [x] Safety/policy foundations, request-body limits, rate limits, validation and local persistence foundations.
- [x] Portfolio non-finite numeric validation hardening in audited head.
- [ ] Full authentication/authorization review and multi-user isolation.
- [ ] Secret scanning, log redaction, provider endpoint/SSRF checks, prompt injection, data poisoning and dependency audit.
- [ ] Threat model and abuse-case tests for agents, tool calls and model outputs.
- [ ] Durable audit logs, monitoring, alerting, backup/restore and disaster recovery.
- [ ] Production deployment, migrations, health/readiness, rollback and incident runbooks.
- [ ] Windows clean-install and upgrade/uninstall verification.
- [ ] Load/performance testing and measured resource budgets.
- [ ] Independent security and financial correctness sign-off.

## 8. Data, training and evaluation deliverables

- [x] Financial dataset preparation and multilingual intent corpus foundations were previously recorded.
- [x] FinQA/rLLM-FinQA benchmark artifacts and multilingual benchmark manifests exist in the tree.
- [ ] Verify dataset licences, provenance, deduplication, contamination and train/validation/test separation.
- [ ] Publish exact dataset manifest, hashes, schemas, splits and reproducible build commands.
- [ ] Verify the 118,044-record filtered dataset and 6,250 multilingual intent examples against actual committed artifacts; do not infer file completeness from prior conversation summaries.
- [ ] Reproduce QLoRA training and evaluation from a clean environment.
- [ ] Compare trained finance model against base model and non-LLM baselines.
- [ ] Language-wise financial QA, numeric consistency, groundedness, hallucination, refusal and code-switching evaluation.
- [ ] Complete final 25-slide presentation, 70-page review document, demo script, viva guide and setup guide; verify artifacts exist and are current.

## 9. Final release gates

- [ ] AMIO single authoritative selector, registry and provider lifecycle verified.
- [ ] No model is marked production-ready based solely on registration or catalogue presence.
- [ ] Exact-head CI passes after final audit/document changes.
- [ ] Full local Windows test and startup walkthrough passes.
- [ ] All P0 security, finance arithmetic, persistence and risk findings closed.
- [ ] Research-only modules are feature-flagged and cannot silently affect production decisions.
- [ ] External data/provider limitations visible in UI and docs.
- [ ] Reproducible evidence pack, research atlas, v2 architecture decision report and release checklist complete.
- [ ] PR #27 reviewed and approved before any merge; keep `main` untouched until explicit approval.

## 10. AMIO implementation tranche (after baseline audit)\n\n- [x] Added `finai_intelligence/amio.py` with an injected-provider orchestration facade.\n- [x] Exported `AMIO` from the `finai_intelligence` package.\n- [x] Added `tests/test_amio.py` for deterministic-only risk routing, optional provider routing for explanation, keyless fallback, open-circuit handling and route-vs-inference distinction.\n- [~] Exposed a read-only AMIO route decision endpoint at `GET /api/v1/models/amio/route` and a typed frontend API client. It intentionally does not invoke/probe providers; provider pool injection and actual inference remain pending.\n- [ ] Add task-specific provider schemas, user/operator remote-transfer consent and end-to-end integration tests. The API route contract has regression tests, but hosted inference is not wired to this endpoint.\n- [ ] Exact-head CI for the latest API/client integration commit is pending; no test execution is claimed until the new commit's workflows complete.\n\n## 11. Release decision

**Decision: NOT READY for production release at this audit snapshot.**

FinAI has substantial implemented foundations and the six workflows passed on source head `84b3250...`. However, AMIO is not yet a complete unified model orchestration system; the broad LLM/SLM/VLM/MLLM/LRM/MoE/world-model catalogue is not the same as integrated runtime capability; hosted inference and live market data are not configured; SwarmTrade at the discussed scale is not verified; full financial execution realism, Windows runtime, security sign-off and final deliverables remain open.

Keep paper trading as the default, live brokerage disabled, no paid services or billing without explicit authorization, and PR #27 draft/open/unmerged until all release gates are evidenced.


## 12. Verification addendum — 2026-12-26

- The explicit model-family catalogue is now included in the response from `GET /api/v1/models/taxonomy` as `model_families`; the earlier implementation had defined the catalogue but omitted it from the returned payload.
- Regression test `test_model_taxonomy_exposes_explicit_llm_family_inventory_without_overclaiming` now exercises the API response and required family/status values.
- Corrective commit: `52d388fbf0df8804a3a767357037d6fa3a194977`.
- Exact-head push CI on that commit: Core Validation **success**, Full Python Regression **success**, Knowledge Substrate Research **success**.
- Exact-head pull-request CI on that commit: Core Validation, Full Python Regression, Knowledge Substrate Research, Research Schema Checks, Concept Bottleneck Research and Agent Skills Validation — **all success**.
- The preceding failing head `8c8a1499a02530959ce0bc3b516192b2489ca9c9` exposed the missing response field. The failure was not hidden: Core Validation had 1,459 passed / 1 failed and Full Python Regression had 2,067 passed / 1 failed. The failure was corrected and the exact new head passed the listed workflows.
- This verifies the tested repository contracts only. It does not complete the outstanding AMIO/provider lifecycle, authenticated market data, venue-specific metadata, strategy-wide robustness, SwarmTrade, full security/deployment review or Windows user-machine validation listed above.
- PR #27 remains draft/open/unmerged; `main` remains untouched. No live brokerage execution is enabled.


## 13. Engineering improvement and Windows runtime verification — 2026-12-27

### Changes committed on `work/finai-completion-research`

- **AMIO remote-data consent:** `AMIO.invoke` requires the literal boolean `remote_data_consent=True` before any hosted-provider call. Missing, false and non-boolean truthy values reject before provider invocation. The route contract tells callers when remote consent is required. Consent applies to one invocation only; the calling UI still needs to disclose the provider and data categories and obtain the user's choice.
- **Single model-selection authority:** the legacy lowercase `llm.task_model_selector.recommend_engine` is now a compatibility adapter over `finai_intelligence.model_selection.select_engine`, rather than a second independent engine policy table. The historical lowercase engine display field remains available, while `canonical_selection` exposes the authoritative decision.
- **Expanded task coverage:** canonical `FORECASTING` and `RETRIEVAL` tasks now have explicit baseline engines, alternatives and evaluation requirements. The Models & Technology explorer and TypeScript task contract expose both routes. Forecasting remains a statistical baseline until out-of-sample evidence supports a more complex model; retrieval remains locally available with optional semantic ranking only as a candidate.
- **Frontend API origin:** `frontend/src/api/base.ts` is now the single source of the API origin for the frontend clients, defaulting to `http://127.0.0.1:8000`. The duplicated client-specific defaults were removed and the remaining stale constant reference was corrected.
- **Local verification tooling:** `scripts/verify-finai-local.ps1` checks API health, API identity, model taxonomy, deterministic AMIO/model-selection routes and frontend HTTP readiness. Optional switches run focused tests and the frontend production build. The script does not mutate the paper-trading ledger.
- **Windows runtime CI:** the Windows job now installs Python and Node dependencies, launches the API and frontend, then invokes the local verification script with focused tests and a production build. This replaces a PowerShell-parser-only check.

### Exact-head verification

Source head: `65af62da8722e84b1c3613e07933bd9970611a9f`.

- Full Python Regression: **2,082 passed, 13 warnings**.
- Core Validation: **success**; backend-keyless, hybrid-RAG, frontend build and Windows runtime jobs all completed successfully.
- Knowledge Substrate Research: **success**.
- Pull-request event workflows: Core Validation, Full Python Regression, Knowledge Substrate Research, Research Schema Checks, Concept Bottleneck Research and Agent Skills Validation — **all success**.
- Windows runtime job: dependency installation succeeded; API and frontend both started on loopback; all local HTTP/route smoke checks passed; focused Python/API tests **77 passed, 1 warning**; TypeScript and Vite production build succeeded. The smoke script reported **8 passed, 0 failed** checks.

### Remaining verification boundary

The Windows result is on a GitHub-hosted Windows runner, not the owner's laptop. The owner must still pull this exact head and run it on their own Windows installation. This tranche does not configure hosted inference, authenticate external market data, integrate a broker, validate strategy profitability or complete the security/deployment sign-off. AMIO consent enforcement is at the Python invocation boundary; the user-facing consent/disclosure interaction remains a caller responsibility.

PR #27 remains draft/open/unmerged and targets `main`; `main` was not modified. The release decision remains **NOT READY for production**.
