# Task-aware model and engine selection

**Status:** implemented as a recommendation API; not a provider orchestration or benchmark claim.

## Default behavior

FinAI's default profile is **Balanced / Recommended**. It selects the smallest appropriate engine for a task and does not treat the 620+ model inventory as a collection to load. Risk, accounting and policy calculations remain deterministic. Forecasting starts with statistical baselines and must beat them in leakage-safe walk-forward and holdout evaluation before promotion. Retrieval uses the existing hybrid lexical/optional-semantic substrate.

The API is:

- `GET /api/v1/models/profiles`
- `GET /api/v1/models/recommendation?task=risk&profile=recommended`

Supported compatibility task keys: `risk`, `volatility`, `forecast`, `retrieval`, `explanation`, `sentiment`, `strategy_suitability`, `options`, `arbitrage`, `backtest`, and `event_context`. Supported profile keys: `recommended`, `fast`, `research`, `offline`.

The legacy lowercase API is now a compatibility adapter over the canonical `finai_intelligence.model_selection` task registry. Its response retains the historical lowercase `selected_engine` alias and includes the full `canonical_selection` object. The canonical registry is the sole source of task policy and engine selection. Forecasting and retrieval are first-class canonical tasks; `sentiment` and `event_context` both map to the source-gated `EVENT_CONTEXT` route.

## Decision table

| Task | Default engine | Alternative | Why |
|---|---|---|---|
| Risk sizing | Deterministic risk budget | Monte Carlo stress research | Financial constraints must be reproducible and fail closed |
| Forecasting | Statistical baseline | ARIMA/GARCH/tree ensembles after evaluation | Simple baselines expose leakage and overfit |
| Retrieval | FTS5 + optional FAISS hybrid | Hosted reranker | Evidence remains available without inference hosting |
| Explanation | Evidence-grounded response | Server-side specialist LLM | No generated answer is claimed without configured inference |
| Sentiment | Unavailable without provider/feed | Abstain | News and inference cannot be fabricated |

## Hardware and deployment rationale

The target Windows 11 laptop (i5-12450HX, 16 GB RAM, RTX 4060 Laptop 8 GB) is a client, not an inference host requirement. This selector never downloads model weights or starts a local inference runtime. The recommendation metadata is hardware-conservative because it uses deterministic and existing API services. Optional hosted model weights and secrets stay server-side. A hosted endpoint is not assumed free, permanent, or available.

## Evidence and limitations

- The endpoint reports `benchmark_evidence=NOT_MEASURED`; no accuracy, latency, VRAM, or throughput numbers are invented.
- A registry recommendation is not provider health, model execution, a trade signal, or a guarantee.
- The research profile does not auto-promote an advanced forecast model; it points to benchmark candidates.
- The offline profile abstains on provider-dependent explanation and sentiment.
- Cloud multi-provider health checks, retries, circuit breakers, quotas, monitoring and failover remain separate outstanding integration work.

## Language and implementation boundary

Python implements the selector alongside the existing FastAPI/model registry because task policy and research baselines already live in Python. TypeScript remains the UI boundary; this tranche adds an API contract only. Rust is not introduced: no measured bottleneck or safety boundary justifies another build toolchain/FFI dependency yet.

## Cost and safety

The selector makes no network calls and incurs no provider cost. Keyless deterministic and retrieval functions remain available. Live brokerage execution remains disabled. The output is advisory metadata; it never places orders.


## Selector consolidation — Dec 27, 2026

The older `llm.task_model_selector.recommend_engine` no longer owns an independent
engine/task decision table. It translates the lowercase v1 compatibility task
names into `finai_intelligence.model_selection.select_engine` calls and maps
the selected engine to a historical display alias. The returned
`canonical_selection` field preserves the authoritative task, profile,
alternatives, evidence level and validation contract.

The canonical selector now includes explicit `FORECASTING` and `RETRIEVAL`
routes. Forecasting starts from a statistical baseline and requires rolling-origin
and holdout validation. Retrieval starts from local evidence retrieval; optional
semantic ranking is not implied to be enabled or better without measured
retrieval metrics. No provider is probed by either read-only recommendation API.
