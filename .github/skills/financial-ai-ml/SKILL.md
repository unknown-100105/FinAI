---
name: financial-ai-ml
description: "Use when designing, selecting, evaluating, integrating, or explaining AI/ML models, LLMs, RAG, embeddings, forecasting, anomaly detection, causal models, model routing, or explainability in FinAI."
---

# Financial AI and ML Engineering

## Mission

Choose the smallest validated method that solves the task. FinAI is a deterministic-first, multi-method financial system, not a requirement to run every model family or send every request to an LLM.

## Required workflow

1. Identify the task, output contract, risk tier, language, privacy class, evidence needs, freshness requirement, latency budget and operating mode before selecting a model.
2. Ask whether AI is needed. Prefer deterministic arithmetic, SQL, typed rules, structured lookup or evidence retrieval when sufficient. Never route accounting, money movement, portfolio limits or hard risk gates to generative inference.
3. Inspect docs/AI_MODEL_ECOSYSTEM_AND_ORCHESTRATION.md, docs/AI_MODEL_TECHNOLOGY_MATRIX.md, docs/DETERMINISTIC_FIRST_MODEL_SELECTION.md and the current model-selection implementation before adding a family or provider.
4. Define a task-specific baseline and evaluation plan. Use leakage-safe temporal splits for market data, representative languages and code-mixing for multilingual tasks, and human/reference evaluation for explanations. Measure abstention and failure behavior, not accuracy alone.
5. Compare candidates on task quality, calibration, robustness, source grounding, latency, reliability, memory/VRAM, deployment complexity, privacy, license, operating cost and offline capability. Benchmark on the actual target path before claiming a winner.
6. Keep registry metadata, selection rationale, alternatives, validation status, deployment constraints and measured resources explicit. A catalogue entry is not an integrated model; a selected model is not proof that an endpoint is configured or healthy.
7. Add provider adapters behind server-side capability and health checks. Handle authentication, quotas, timeouts, retries, circuit breaking, idempotency, fallback and safe degradation without exposing secrets to the browser.
8. Ground financial explanations in deterministic outputs and traceable evidence. Preserve source identity, timestamps, retrieval provenance and uncertainty. Do not allow a model to rewrite authoritative ledger or risk state.
9. Add regression tests for no-key operation, provider absence/failure, malformed outputs, timeout and offline mode. Run exact-head CI before reporting completion.

## Model-family discipline

Consider classical ML, statistical time-series, deep learning, graph, causal, Bayesian/probabilistic, anomaly detection, clustering, retrieval, language, vision and other catalogued families only when a concrete FinAI task requires them. The 32-category matrix is a reference taxonomy, not an implementation mandate. A trading strategy is not a model family.

Do not use a neural forecaster merely because it is newer than ARIMA/GARCH or a tree model. Establish a credible baseline, sufficient point-in-time data, leakage-resistant validation and a measurable improvement first. Causal claims need identification assumptions and falsification tests. Reinforcement learning must remain in controlled offline simulation unless a separately approved scope defines stronger controls.

## Provider, model and cost boundaries

- Do not hardcode credentials, place secrets in prompts, frontend bundles, logs or committed fixtures, or assume environment variables are configured.
- Do not silently download large model weights. Display size, hardware requirements, license and user action before any optional local install.
- Do not assume a public model endpoint is free, reliable, licensed for the use, or available in the user's region.
- Preserve the keyless ₹0 path with deterministic tools, local storage, fixtures and supported local retrieval.
- Report resource fields as NOT_MEASURED when no reproducible benchmark exists. Never invent latency, accuracy, VRAM or throughput.
- A second model, critic or council call is justified only when its expected verification value exceeds cost/latency and evidence is independently available.

## FinAI boundaries

The existing model selector and Models & technology workspace are read-only recommendation surfaces. Do not turn informational alternatives into an execution override, provider-health assertion or risk-control bypass. Keep literal stair, STAI and EPO unresolved unless the project owner supplies an authoritative meaning.
