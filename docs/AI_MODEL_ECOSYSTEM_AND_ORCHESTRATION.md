# FinAI AI Model Ecosystem and Intelligent Orchestration Specification

**Status:** Product requirement and architecture specification  
**Related documents:** [AI/model technology decision matrix](AI_MODEL_TECHNOLOGY_MATRIX.md), [master product vision](FINAI_MASTER_PRODUCT_VISION.md), [Trading Intelligence](TRADING_INTELLIGENCE.md)  
**Default user experience:** **Recommended / Best for Me**  
**Operating preference:** Cloud/online inference when an authorized provider is available; do not require users to download large model weights. Preserve an offline/keyless fallback.

This specification captures the AI model ecosystem discussed for the Trading Intelligence Platform. It is not a mandate to install every listed model. The roughly 620 candidate models/technologies are a discovery inventory; the 32-category taxonomy is the classification framework. Candidate count and catalogue completeness must be verified against the maintained inventory rather than asserted from a category count.

## 1. Core idea

FinAI is a **multi-model, multi-method intelligence system**, not a single-LLM application and not a collection of models all running simultaneously.

For every task, the platform should:
1. Understand the user's intent, language, data sensitivity and required output.
2. Decide whether AI is needed at all.
3. Prefer deterministic calculations, SQL, rules, structured lookup or retrieval when they are sufficient.
4. Select the smallest validated model or combination of models that can perform the task.
5. Consider quality, uncertainty, freshness, latency, reliability, cost, licensing, hardware, provider health and privacy.
6. Optionally ask a second independent model, critic or specialist to verify a high-impact result.
7. Reconcile model outputs with source evidence and deterministic calculations.
8. Abstain or return a safe, explicit limitation when confidence, evidence or required inputs are inadequate.
9. Record the selection and evidence in an inspectable decision trace.

The router must never choose a model because it is fashionable, large or available if a simpler deterministic method is safer and sufficient.

## 2. Default model-selection experience

### 2.1 Default: Recommended / Best for Me

This is the default mode. The user should not have to choose a model manually for every request.

The selector automatically chooses a model, engine or ensemble using:
- Task and intent classification.
- Language and code-mixing support.
- Task difficulty and expected reasoning depth.
- Accuracy and calibration evidence on the relevant task.
- Evidence quality, source freshness and data availability.
- User's configured online/offline preference.
- Provider health, rate limits, timeout history and fallback availability.
- Hardware and runtime capacity where local execution is considered.
- Latency and throughput requirements.
- Cost and quota limits.
- Privacy/data residency and sensitivity.
- Uncertainty, financial impact and risk tier.
- Licensing and deployment restrictions.

The UI must explain **why this method was selected**, which alternatives were considered, and what limitations remain.

### 2.2 Other profiles

| Profile | Selection policy |
|---|---|
| **Recommended / Best for Me** | Default. Automatically select the best supported method for task, user constraints and current capability. Prefer hosted inference for large models when an authorized provider exists; use deterministic/local fallback when not. |
| Fast | Prefer low-latency deterministic tools, cached results, bounded lexical retrieval and smaller models; avoid unnecessary council calls. |
| Balanced | Balance answer quality, latency, cost and resource use; use a second verifier only when value justifies it. |
| High Accuracy / Research | Compare multiple independently selected candidates, retrieve additional evidence, run critic/verification stages and expose uncertainty. Higher latency/cost is permitted only within configured limits. |
| Offline Only | No network inference or live provider calls. Deterministic tools, local databases, local lexical retrieval and any explicitly installed local models only. Clearly report unavailable capabilities. |

The user may override the selection, but overrides must respect policy, configured providers and hard safety gates. Never claim a cloud model is available unless the provider is actually configured and healthy.

### 2.3 Cloud-first, no-large-download requirement

- Large language, vision and specialist model weights should not be downloaded by default.
- Use remote inference endpoints only when the user/operator has explicitly configured an authorized provider or FinAI has a funded/managed endpoint.
- A public model name or open-source licence does not mean hosted inference is free or available.
- Never hardcode API keys. Use secure configuration and secret storage.
- If there is no API key or managed endpoint, the platform must still work in keyless mode using deterministic finance engines, local retrieval, rule-based processing, fixtures and supported local models.
- Do not silently download multi-gigabyte weights.
- Any optional local model installation must display size, license, expected RAM/VRAM, runtime and disk requirements, and an explicit user action.
- No paid cloud, hosted GPU, subscription or API account is assumed in the baseline.

## 3. Model and intelligence families

The following named families are examples to catalogue and evaluate, not claims of integration or an exhaustive list of the 620 candidates.

### 3.1 Language, reasoning and code models
- LLMs and SLMs.
- Vision-language models (VLMs), multimodal LLMs (MLLMs).
- Mixture-of-Experts (MoE) models.
- Reasoning-focused models and domain-specialized finance models.
- Multilingual and code-switching models.
- Code models for developer assistance and controlled code generation.
- Agentic/planning models.

Example families/names to evaluate when relevant: Qwen, Llama, Mistral, Gemma, DeepSeek, Phi, T5/FLAN-T5, BERT-family encoders, Sarvam and other Indian-language models. Model/version selection must be checked for current availability, licence, provider support and benchmark evidence before integration.

### 3.2 Classical machine learning
- Linear/logistic regression, regularized regression.
- Decision trees, random forests, extra trees.
- Gradient boosting: XGBoost, LightGBM, CatBoost.
- SVM, k-nearest neighbours, naive Bayes.
- Ranking, calibration and ensemble methods.

### 3.3 Deep learning and sequence models
- MLP, CNN, RNN, LSTM, GRU.
- Temporal convolution and attention models.
- Transformers and state-space/sequence models.
- Autoencoders and representation learners.

### 3.4 Time-series and statistical models
- Naive, seasonal-naive, drift and moving-average baselines.
- AR, MA, ARMA, ARIMA, SARIMA, ARIMAX/SARIMAX.
- ARCH, GARCH, EGARCH and volatility models.
- State-space/Kalman filters.
- Hidden Markov Models (HMM), Markov switching and change-point detection.
- Forecasting models such as N-BEATS, N-HiTS, Temporal Fusion Transformer (TFT), PatchTST and Chronos; TimeGPT only if provider/licensing/cost terms are acceptable.
- LSTM/GRU and other neural forecasters only when they beat simpler baselines.

### 3.5 Graph and network intelligence
- Knowledge graphs and graph algorithms.
- GCN, GAT, GraphSAGE and temporal graph networks (TGN/TGAT).
- Graph embeddings and graph link prediction.
- Dynamic dependency and exposure networks.

### 3.6 Causal and counterfactual models
- Structural Causal Models (SCMs), causal DAGs and Do-calculus.
- Causal discovery, including DYNOTEARS candidates.
- Treatment/intervention effect estimation.
- Counterfactual and scenario simulation.
- Causal graph neural networks where justified.

### 3.7 Bayesian and probabilistic methods
- Bayesian regression and hierarchical models.
- Bayesian networks.
- Probabilistic forecasting and calibrated predictive distributions.
- Gaussian processes where scale permits.
- Monte Carlo and uncertainty propagation.

### 3.8 Reinforcement learning and decision models
- Q-learning, DQN, PPO, SAC and related algorithms.
- Contextual bandits and offline policy evaluation.
- Constrained and risk-sensitive RL.
- Strategy learning only in controlled simulation; no live trading authority.

### 3.9 Anomaly, fraud and regime detection
- Isolation Forest, One-Class SVM, robust covariance.
- Autoencoder-based anomaly detection.
- Change-point and regime detection.
- Transaction fraud and account compromise classifiers.
- Deterministic fraud/risk rules remain first-line controls.

### 3.10 Clustering and representation learning
- K-means, hierarchical clustering, DBSCAN/HDBSCAN, Gaussian mixtures.
- PCA and other dimensionality reduction.
- Contrastive learning, metric learning and embeddings.
- Regime and instrument grouping.

### 3.11 Generative, vision, speech and multimodal
- Text generation and structured extraction.
- Document OCR/layout models and table extraction.
- VLM/chart understanding when image inputs materially add information.
- Speech recognition, speech synthesis and audio understanding only for approved voice workflows.
- Multimodal models for text/table/chart combinations only with explicit data provenance.
- Image/video generation is not a required core trading capability.

### 3.12 Retrieval, embeddings and memory
- Sparse lexical retrieval (FTS5/BM25).
- Dense embeddings and vector search (FAISS).
- Hybrid retrieval and Reciprocal Rank Fusion (RRF).
- Rerankers, query expansion and evidence selection.
- Hierarchical retrieval and STAIR (Structure Aware Information Retriever).
- Knowledge graph, ontology and temporal retrieval.
- Memory stores with explicit user controls and provenance.

### 3.13 Optimization, control, simulation and symbolic methods
- Linear, quadratic, convex and mixed-integer optimization.
- Portfolio optimizers: Markowitz, risk parity, Black-Litterman and constrained allocation.
- Kelly-style sizing only with conservative caps and explicit assumptions.
- Monte Carlo, agent-based simulation and digital twins.
- Constraint solvers, symbolic rules, finite-state machines and theorem/rule engines.
- Game-theoretic and adversarial models for research.
- Evolutionary/swarm methods only when they demonstrate a clear advantage.

## 4. Thirty-two-category taxonomy

Maintain the 32-category matrix as the canonical taxonomy. Each candidate must map to one primary category and may have secondary tags.

1. Language & Reasoning
2. Transformer Architectures
3. Classical Machine Learning
4. Deep Learning
5. Sequential & Time-Series
6. Statistical Forecasting
7. Graph & Network Intelligence
8. Causal AI
9. Bayesian & Probabilistic Models
10. Reinforcement Learning
11. Multi-Agent Systems
12. Anomaly & Fraud Detection
13. Clustering & Unsupervised Learning
14. Dimensionality Reduction & Representation Learning
15. Generative AI
16. Computer Vision
17. Speech & Audio
18. Multimodal Intelligence
19. Embedding & Retrieval
20. Memory & Knowledge Systems
21. Optimization & Search
22. Robotics & Control
23. Symbolic & Logic Systems
24. Decision Intelligence
25. Game Theory
26. Digital Twin & Simulation
27. Financial & Quantitative Models
28. Biological-Inspired Computing
29. Self-Learning & Adaptive Systems
30. AI Architecture & Intelligence Frameworks
31. Non-Model Intelligence Engines
32. Meta-Intelligence

The full applicability, implementation and evidence status lives in `AI_MODEL_TECHNOLOGY_MATRIX.md`. Do not change the taxonomy count casually; propose a versioned taxonomy change with migration notes.

## 5. Trading Intelligence implementation tiers

Tiers are prioritization, not a claim that every listed method is already implemented.

### Tier 1 — Core first
- Deterministic calculations and financial/risk rules.
- Data ingestion, validation, ETL and feature pipeline.
- Tabular ML candidates: XGBoost, LightGBM and CatBoost, compared with linear/logistic baselines.
- ARIMA/SARIMA and GARCH/EGARCH statistical baselines.
- HMM/Markov-switching and change-point regime detection.
- Risk engine: VaR/CVaR/Expected Shortfall, Monte Carlo, stress, liquidity and drawdown.
- Portfolio optimization: Markowitz, Black-Litterman, risk parity, capped Kelly and explicit constraints.
- Causal foundations: SCM, DAGs, causal discovery and counterfactuals, initially research-gated.
- Anomaly detection.
- NLP, sentiment, event extraction, embeddings and RAG.
- Model/task router and capability registry.
- Deterministic policy/authority engine.
- Evaluation, calibration, monitoring, abstention and fallback.

### Tier 2 — Advanced intelligence
- TFT, N-BEATS/N-HiTS, PatchTST and ensemble forecasting.
- GNNs, graph intelligence and knowledge graphs.
- Bayesian and probabilistic models.
- RL for offline strategy learning in simulation only.
- Monte Carlo simulation, market scenarios and digital twin.
- Model Council, consensus, arbitration and independent critics.
- Multimodal chart/VLM analysis.
- Execution and market microstructure models: slippage, market impact, transaction costs, liquidity and execution optimization.

### Tier 3 — Research and experimental
- Multi-agent reinforcement learning.
- Causal discovery at scale and dynamic causal graphs.
- World models.
- Neuro-symbolic reasoning.
- Synthetic market generators.
- Autonomous strategy evolution.
- Adaptive model architectures.
- Self-improving agents.

Tier 3 must be isolated, reproducible, bounded and simulation-only. No self-modifying production policy or autonomous real-money execution.

## 6. Multi-model orchestration architecture

### 6.1 Components
1. **Intent and task classifier:** classify task, domain, language, sensitivity, urgency and risk.
2. **Capability registry:** records each model/engine's task skills, language coverage, modality, licence, provider, endpoint, cost, resource needs, latency and health.
3. **Policy gate:** determines which tools/models may process the request and which data can be sent externally.
4. **Task planner:** decomposes complex requests into typed subtasks and dependencies.
5. **Model/engine selector:** chooses deterministic tools, retrieval, statistical models or LLMs using measured capability data.
6. **Execution adapters:** invoke Python engines, external providers, local models or specialised services through stable contracts.
7. **Evidence retriever:** retrieves source documents, market data, structured facts and provenance.
8. **Validator/critic:** checks schema, arithmetic, citations, policy and cross-method consistency.
9. **Arbitrator/consensus:** resolves disagreement, reports unresolved uncertainty and can abstain.
10. **Trace and evaluator:** stores the selected path, inputs/versions, evidence references, timings, costs, failures and final disposition.
11. **Fallback manager:** handles timeouts, rate limits, provider outage and unsupported tasks without silently changing the meaning of the task.

### 6.2 Routing examples
| User task | Preferred method | Optional escalation |
|---|---|---|
| Calculate P&L, fees or position size | Decimal-backed deterministic finance engine | Independent deterministic invariant checks |
| Check policy, authority or order eligibility | Rules and policy engine | Human review; never LLM override |
| Find a fact in local financial documents | FTS5/SQL, then hybrid retrieval | Reranker or STAIR when benchmark supports it |
| Explain retrieved finance evidence | Retrieval + constrained LLM | Independent critic for material claims |
| Forecast volatility | GARCH/EWMA baselines | Compare probabilistic or neural candidates |
| Forecast a price/time series | Naive/seasonal/statistical baseline | XGBoost/TFT/PatchTST only after walk-forward comparison |
| Detect market regime | HMM/change-point/statistical baseline | Graph or neural sequence model if evidence supports it |
| Detect anomalous transactions | Deterministic rules + tabular anomaly/classification model | Human investigation |
| Portfolio stress | Deterministic risk engine + Monte Carlo/scenario engine | Research-only causal/graph scenario model |
| Multilingual finance query | Language detection + semantic routing + retrieval | Language-specialist model and translation-equivalence validation |
| Chart interpretation | Structured price data first | VLM only when image-only information matters |
| Research a new strategy | Bounded experiment planner + backtester | Model council for hypothesis critique, never execution |

## 7. Model Council, consensus and arbitration

Use a council only when the task's risk, ambiguity or expected value justifies the additional cost and latency.

Possible roles:
- **Primary specialist:** performs the task.
- **Independent verifier:** independently checks important claims or calculations.
- **Critic:** searches for missing assumptions, leakage, unsupported claims and failure cases.
- **Domain specialist:** handles a specialised subproblem such as time-series, options or multilingual finance.
- **Arbitrator:** compares outputs against evidence, deterministic results and policy.

Rules:
- Prefer independent methods/providers over repeated calls to the same model.
- Do not use majority vote as truth. Three correlated models can repeat the same error.
- Numeric outputs must be recomputed by deterministic engines.
- Every material factual claim must map to evidence or be labelled as an inference/assumption.
- Use calibrated confidence only when calibration data exists; otherwise report qualitative uncertainty or “not calibrated”.
- Preserve disagreement. Do not average incompatible outputs without a defined statistical basis.
- Escalate to human review or abstain when critical disagreement remains.
- Council invocation must be bounded by a configurable cost/latency budget.

## 8. Evaluation and promotion gates

A model is not promoted because it returns fluent answers or performs well on a public leaderboard.

Required evaluation:
- Task-specific train/calibration/validation/holdout splits.
- Time-aware splits for financial series; no look-ahead or leakage.
- Baselines appropriate to the task.
- Accuracy/utility metrics, calibration, uncertainty and abstention.
- Robustness across regimes, instruments, languages and missing/stale data.
- Latency p50/p95, throughput and peak RAM/VRAM.
- Provider reliability, timeout and rate-limit behavior.
- Cost per request/task and quota behavior.
- Licensing, security, privacy and data residency.
- Reproducible seeds, dataset versions, model hashes and exact code commit.
- Regression and shadow-mode monitoring before production promotion.

Promotion states:
1. Catalogued.
2. Candidate selected.
3. Reproducible baseline evaluated.
4. Research prototype.
5. Shadow-tested.
6. Approved for bounded production task.
7. Monitored / rollback-ready.
8. Deprecated or rejected.

No model should move directly from catalogue to production.

## 9. Multilingual model strategy

Initial languages: English, Tamil, Telugu, Kannada and Malayalam.

- Detect script and language; support code-mixed and transliterated input.
- Maintain canonical financial entities, units, dates, quantities, currencies and semantic roles.
- Compare multilingual encoders and LLMs against language-specific models where appropriate.
- Evaluate each language independently; aggregate scores must not hide poor Tamil/Telugu/Kannada/Malayalam performance.
- Test translation invariance: semantically equivalent questions in supported languages should produce equivalent calculations and evidence.
- Use deterministic financial computation independent of output language.
- If the best language model is unavailable, fall back to a supported translation/semantic pipeline and disclose the limitation.
- Never invent translation confidence or language quality scores.

## 10. Resource, deployment and user-machine strategy

Primary user runtime target: Windows 11, Intel i5-12450HX, 16 GB RAM, NVIDIA RTX 4060 Laptop GPU with 8 GB VRAM.

This profile is a constraint for optional local workloads, not a reason to download large models:
- Default to cloud/online inference when an explicitly configured, authorized provider exists.
- Keep deterministic local functionality and local retrieval available.
- Local model support is optional, small/quantized and explicitly installed.
- Detect available CPU/RAM/VRAM before selecting local execution.
- Do not assume 30B–70B parameter models are feasible on the laptop.
- Do not install CUDA-heavy stacks or large model weights as a prerequisite for the application.
- Show resource estimates only when measured or sourced; otherwise mark them as estimates.
- Provide provider-agnostic adapters so a user can change model provider without rewriting application logic.

## 11. Governance and safety constraints

- LLMs cannot alter account balances, ledger entries, risk limits, position sizing, market data or policy decisions.
- No live brokerage order placement or real-money autonomous execution.
- Treat model output and retrieved documents as untrusted input.
- Enforce strict schemas, validation, authorization, rate limits and tool allowlists.
- Protect secrets and redact sensitive data before external provider calls.
- Keep an audit trace of model selection, provider, version, prompt/template version, tool calls, evidence, validation and fallback.
- Require user confirmation for consequential external actions.
- Fail closed when critical evidence or required inputs are absent.
- Separate financial advice/explanation from deterministic calculation and educational research; no guaranteed returns.

## 12. Candidate inventory schema

Maintain one machine-readable inventory (JSON/YAML/SQLite) with one record per candidate. Suggested fields:

- `candidate_id`, canonical name, aliases, family, primary category, secondary tags.
- Provider/maintainer, model/version, repository/model-card URL and source date.
- Licence, commercial-use terms, redistribution and attribution requirements.
- Task capabilities, modalities, languages and context/window constraints.
- Deployment: hosted/local/both; supported API/protocol; region and availability.
- Weight size if local, quantization options, measured RAM/VRAM, CPU/GPU requirements.
- Pricing, free quota, rate limits and whether terms are recurring/temporary/unknown.
- Benchmark sources and FinAI's own benchmark results with dataset/split/commit.
- Quality, calibration, uncertainty, abstention, latency and reliability metrics.
- Privacy/data residency and security assessment.
- Status: catalogued/candidate/evaluated/prototype/shadow/approved/deprecated/rejected.
- FinAI task fit, baseline comparison, decision rationale and known limitations.

Do not claim the catalogue contains exactly 620 usable or verified models until records are deduplicated, source-checked and counted. Preserve the previously discussed “~620” scope as an inventory target/context, not an integration count.

## 13. Named research candidates and methods to preserve

The following names appeared in the prior model discussion or project work and should remain discoverable in the catalogue where applicable:
- XGBoost, LightGBM, CatBoost.
- ARIMA/SARIMA, GARCH/EGARCH, HMM/Markov switching.
- LSTM, GRU, TFT, N-BEATS, N-HiTS, PatchTST, Chronos, TimeGPT.
- GCN, GAT, GraphSAGE, TGN/TGAT.
- SCM, DAG, DYNOTEARS, Do-calculus and counterfactual simulation.
- Bayesian models, Monte Carlo.
- PPO, SAC, DQN.
- Qwen, Llama, Mistral, Gemma, DeepSeek, Phi, Sarvam and multilingual/domain model candidates.
- Embedding/reranking models including the existing Qwen3-Embedding-0.6B usage.
- FTS5, FAISS, RRF and STAIR.
- Deterministic finance engines, SQL, policy/rule engines and optimization solvers.

The named list is a candidate set, not an endorsement, installed dependency list or claim that every current version is accessible.

## 14. Acceptance criteria

- [ ] Default Recommended / Best for Me profile is the first-run selection.
- [ ] User can inspect and override Fast, Balanced, High Accuracy / Research and Offline Only profiles.
- [ ] Capability registry stores source, licence, deployment, language, resource, cost and evidence metadata.
- [ ] Deterministic-first routing handles finance arithmetic, risk, accounting and policy without an LLM.
- [ ] Provider adapters are replaceable; no provider is a hard dependency.
- [ ] No large model download occurs without explicit user action.
- [ ] Keyless/offline mode remains useful and is covered by clean-environment tests.
- [ ] Router handles provider outage, timeout, quota and unsupported language/task safely.
- [ ] Model Council is bounded, evidence-grounded and does not use majority vote as truth.
- [ ] Every candidate promotion has baseline, leakage-safe evaluation, resource/cost evidence and a decision record.
- [ ] Multilingual tests cover English, Tamil, Telugu, Kannada and Malayalam independently.
- [ ] Audit traces explain model selection, evidence, disagreement, fallback and abstention.
- [ ] No live trading execution or LLM override of deterministic controls.
- [ ] Exact-commit CI and actual Windows 11 runtime acceptance are recorded separately.

## 15. Implementation status and honest boundary

This document records target behavior. The repository has existing Python/TypeScript foundations, a multilingual TF-IDF intent router, local FTS5/optional FAISS retrieval, RRF/provenance work, deterministic finance engines, optional provider adapters and an existing model/technology matrix. That does **not** mean the complete adaptive model selector, cloud inference service, health/failover UI, model council, 620-entry verified inventory, multilingual quality suite or all candidate model families are implemented.

These remain separate implementation and acceptance tasks. No model is marked production-approved without its own evidence.
