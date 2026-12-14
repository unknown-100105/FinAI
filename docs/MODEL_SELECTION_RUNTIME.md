# Model selection runtime: operational contract

FinAI's authoritative selector is `finai_intelligence/model_selection.py`, exercised by `tests/test_model_selection.py`. It is intentionally distinct from `trading_intelligence/catalog.py`: the latter describes market instruments and trading strategies, while the selector chooses computational engines for product tasks.

## Default and profile behavior

- **BALANCED — Recommended / Best for Me** is the default.
- **FAST** prefers deterministic and low-resource paths.
- **RESEARCH** exposes alternatives for comparative experiments; research alternatives are not automatically promoted.
- **OFFLINE** forbids remote inference and falls back to deterministic/template capability.

The selector routes risk sizing to deterministic rules, technical screening to signal-processing baselines, options analysis to deterministic pricing/Greeks, and chronological backtest validation to a validation engine. It identifies statistical/econometric, optimization, causal/graph, Monte Carlo, anomaly and hosted multilingual alternatives as candidates with explicit evidence requirements. Model families are not trading strategy IDs.

## Cloud-first and keyless behavior

No client model weights are downloaded. Hosted multilingual generation is optional and server-side; when no provider is available, the selector returns a degraded template-only state rather than inventing model output. Event/news context is unavailable without a configured source. Deterministic financial calculations and risk policy remain authoritative regardless of language-model availability.

This selector is a policy/routing decision, not an endpoint health probe. `hosted_provider_available` must only be supplied by trusted server-side health/configuration logic, never accepted from an untrusted browser as proof of provider health. The selected engine does not imply live market data, a trading signal, or broker authorization.

## Comparison and promotion discipline

The selector's task specifications state the chosen baseline, alternatives, rationale and validation criteria. Quantitative accuracy, calibration, latency, throughput, CPU/GPU/RAM/VRAM, license, privacy and cost must be recorded from repeatable measurements before a model is promoted. No benchmark is asserted by the selector itself.

The client's Windows 11 / Intel i5-12450HX / 16 GB RAM / RTX 4060 Laptop GPU 8 GB profile is a resource constraint for user experience. Cloud-first inference means these client resources do not host large model weights. No local inference runtime is required.

## Scope boundaries

The complete 32-category model taxonomy is a reference catalog, not a demand to instantiate all families. The minimal effective set is deterministic financial/risk engines plus transparent statistical/signal baselines, with optional hosted multilingual inference. Deep temporal models, tree ensembles, Bayesian models, GNNs, SCMs, RL and other candidates require task-specific ablations and chronological validation before integration. RL remains research/simulation only.

Literal `stair` and `STAI` remain unresolved in the scope checklist; `EPO` remains unresolved and is not silently mapped to equity, IPO or options. Live brokerage execution remains disabled. No permanent-free hosted inference or live market feed is promised; ₹0 operation covers deterministic features and fixture-based development, not third-party compute.
