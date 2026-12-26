# FinAI

Offline-first financial learning and calculation workspace. The default experience
runs without provider API keys and does not fabricate live market or account data.

## Features currently exposed in the local demo
- Offline finance chat with deterministic calculator routing, knowledge cards, and lexical RAG fallback with source citations
- Compact educational seed corpus for lexical RAG; optional semantic retrieval
- EMI, SIP, compound-interest and monthly budget planner (deterministic)
- Manual portfolio valuation, P/L, position weights, sector/asset-class allocation diagnostics, concentration, coverage warnings, stress sensitivity and target-weight rebalancing planner with optional transaction-cost estimates (indicative only)
- Persistent local paper-trading simulator with simulated fills, fees, cash limits, average-cost basis, realized/unrealized P/L, full-history export and validated restore; persistent pause/resume control blocks new simulated orders until explicitly resumed; configurable per-order gross-notional guard (₹100,000 default) and per-symbol exposure cap (₹250,000 default)
- Study Hub and links to official Indian finance sources
- API documentation, health status and model registry
- Keyless Trading Intelligence screen for supplied or synthetic OHLCV: EMA trend, momentum, mean reversion, breakout, data/cost gates and capped illustrative risk sizing; options and provider-dependent strategies abstain.
- Pairs research lab: OLS log-price hedge ratio, AR(1) half-life, frozen calibration/holdout z-score and two-leg cost gate; formal cointegration testing and paired backtesting remain deferred.
- Keyless Trading Intelligence screen for user-supplied or synthetic OHLCV: EMA trend, momentum, mean reversion, breakout, data/cost gates and capped illustrative risk sizing; options and provider-dependent strategies abstain.
- Market/crypto endpoint contracts that clearly report providers as unconfigured

## Windows clone and test runbook

For a clean Windows 11 checkout of the active review branch, follow [Clone, run and verify FinAI](docs/CLONE_AND_TEST_WINDOWS.md). It includes branch-safe clone/pull commands, the supported Python/Node versions, launch steps and local test commands.

## Quick start
Quick launch on Windows 11: run `powershell -ExecutionPolicy Bypass -File .\scripts\start-finai.ps1` (it creates the Python virtual environment, installs dependencies, starts the local API and frontend, and opens the app). See [Local setup](docs/LOCAL_SETUP.md). Requires Python 3.11 and Node 20.

## API
- FastAPI docs: `/docs`
- Health: `/health`
- Chat: `POST /api/v1/chat`
- Calculators: `POST /api/v1/finance/emi`, `/sip`, `/compound-interest`, `/budget`
- Portfolio: `POST /api/v1/portfolio/analyze`, `POST /api/v1/portfolio/rebalance-plan` (target-weight planner with optional basis-point cost estimates; suggestions only)
- Trading Intelligence: GET /api/v1/trading-intelligence/strategies, /catalog, /status; POST /analyze, /scan and /pairs/analyze (caller-supplied candles only; no live feed or broker execution).
- Trading Intelligence: GET /api/v1/trading-intelligence/strategies, /catalog, /status; POST /analyze, /scan and /pairs/analyze (caller-supplied candles only; no live feed or broker execution).
- Correlation-aware risk preview: `POST /api/v1/portfolio-risk/correlation-preview` (explicit caller-supplied weights, volatilities and complete PSD correlation matrix; preview only, no orders). See [risk preview limits](docs/CORRELATION_AWARE_RISK_PREVIEW.md).
- Paper trading: `GET /api/v1/paper-trading/portfolio`, `GET/POST /api/v1/paper-trading/orders`, `POST /api/v1/paper-trading/orders/suitability-gated` (BUY-only, idempotent, paper-only; rechecks caller-supplied suitability and event-context freshness inside the SQLite transaction), `POST /api/v1/paper-trading/reset`; statistics: `GET /api/v1/paper-trading/summary`; export: `GET /api/v1/paper-trading/export`; confirmed restore: `POST /api/v1/paper-trading/import`
- Catalogs: `GET /api/v1/resources`, `/api/v1/compliance/catalog`
- Knowledge search: `POST /api/v1/knowledge/search` (local RAG, lexical fallback)
- Knowledge Search returns an ephemeral SHA-256 evidence identity for safe HTTPS-backed excerpts; source authenticity is not independently verified and ledger persistence is opt-in.

## Optional research API: temporal evidence assessment

With FINAI_ENABLE_PROVENANCE_RESEARCH=1, the provenance panel can assess
publication age and explicit validity windows separately. It does not use
retrieval time as publication time or fetch/authenticate sources. Freshness
scores are heuristics, not truth probabilities. See [Local setup](docs/LOCAL_SETUP.md).

## Safety and limitations
This is a demo and educational application. Calculator results depend on the supplied
assumptions. No bank account connection, real payment, card operation or broker trade execution is enabled. Paper trading is a local simulator only, uses entered prices, and has no live quote feed. Simulated orders are capped at ₹100,000 gross notional each and ₹250,000 projected value per symbol by default; both limits are configurable and never connect to a broker. Live market and crypto data require providers that are not
configured in this repository's keyless default. Model candidates are not proof of
runtime availability. Do not use this build as a production financial system.

## Project
Core backend code remains under `app/`, finance calculations under
`finance_engine/`, portfolio logic under `portfolio/`, and the research lab under
`research/`. This completion branch is intended for review and local testing;
it does not merge into `main`.

## Optional research API
The multilingual concept bottleneck candidate is isolated and disabled by default. To enable its local API, set `FINAI_ENABLE_CONCEPT_BOTTLENECK=1` before launching the backend. It exposes `POST /api/v1/research/concepts` with English-only or selected Tamil/Hindi lexicon modes. This is a heuristic concept extractor—not NCM, a trained semantic model, or personalized financial advice. See [research/concepts](research/concepts/README.md) and [local setup](docs/LOCAL_SETUP.md).

## Optional research API: cyclic feedback stress

A bounded fixed-point sensitivity candidate is available, disabled by default.
Set `FINAI_ENABLE_CYCLIC_STRESS_PROPAGATION=1` before starting the backend to
enable `POST /api/v1/research/portfolio-risk/cyclic/propagate`. It supports
assumed cyclic exposure graphs and returns a convergence trace. It is not causal
discovery, calibrated systemic risk, or a forecast. Full request examples and
constraints are documented in [Local setup](docs/LOCAL_SETUP.md).
## Optional research API: claim-to-evidence check

The provenance research API includes a keyless claim-check baseline, disabled by
`FINAI_ENABLE_PROVENANCE_RESEARCH=1`. It checks lexical coverage, explicit
numeric values/units and simple negation against submitted excerpts, and reports
source disagreement instead of hiding it. This is not semantic entailment or
fact-checking, and it does not gate production chat. See
[Local setup](docs/LOCAL_SETUP.md) for the endpoint and example payload.
The research checker compares claims sentence-by-sentence and returns the specific matched and contradicting sentences. Mixed statements inside one source are reported as conflicting; the heuristic remains fallible.

## RAG evidence freshness metadata

Knowledge Search and local chat RAG now return a temporal assessment for each
retrieved excerpt. The corpus `date` field is treated as **unverified metadata**:
`date_verified` is always false. A default 180-day heuristic window labels
items FRESH (at most half the window), AGING (within the full window), STALE
(older than the window), FUTURE, or UNKNOWN. The linear freshness score is a
heuristic—not trust, truth, or calibration. Missing seed dates remain UNKNOWN.
The assessment is visible in Knowledge Search and chat source cards and **does
not reorder or filter retrieval**. It does not infer legal validity periods.
## Architecture and model-selection decisions

FinAI's full 32-category AI/model reference catalog, selected-versus-deferred rationale, language/technology decisions, cloud-first inference boundary, ₹0 operating path and STAIR clarification are maintained in [docs/AI_MODEL_TECHNOLOGY_MATRIX.md](docs/AI_MODEL_TECHNOLOGY_MATRIX.md). The catalog is a scope checklist, not a requirement to load or implement every model. Predictive/trading performance is never inferred from software CI passes.

## AI agent skills

Project-specific Agent Skills for quantitative research, backtesting and risk, financial AI/ML, market-data engineering, production engineering and GitHub workflows live under [.github/skills/](.github/skills/). Use the smallest relevant skill set for each task. These are reusable agent instructions, not model fine-tuning or proof that a feature is implemented. See [the skills guide](docs/AI_AGENT_SKILLS.md).


The programming-language review and migration criteria are documented in [docs/PROGRAMMING_LANGUAGE_ARCHITECTURE_AUDIT.md](docs/PROGRAMMING_LANGUAGE_ARCHITECTURE_AUDIT.md). The current stack remains Python/FastAPI, React/TypeScript and SQLite/SQL; native-language migrations require measured bottlenecks and numerical-equivalence tests.


## Causal Risk Lab (research-only)

The Causal Risk Lab is available in the workspace navigation on the
`work/finai-consolidation` branch. It supports hypothetical counterfactual
scenarios on an explicitly assumed linear structural graph, caller-supplied
sample discovery (NOTEARS-style linear baseline and lagged Ridge screening),
stability checks, graph validation and reproducible tail-scenario sampling.

It does **not** establish causal identification, validated market prediction,
or investment alpha. The local Lab does not fetch market-proxy data or silently
invent empirical correlations. See [Causal Risk Lab](docs/CAUSAL_RISK_LAB.md)
for the API, usage and validation boundaries.


## Multilingual offline chat baseline

On the consolidation branch, FinAI's offline chat includes a bounded deterministic
finance workflow for English, Tamil, Telugu, Kannada and Malayalam. It supports
localized EMI, SIP and compound-interest prompts, selected offline finance topics,
and script-based Auto-detect. This is not general-purpose translation or unrestricted
multilingual conversation; supported phrases and topics are explicit and finite.
See [five-language chat](docs/MULTILINGUAL_CHAT.md) for supported behavior and limits.
