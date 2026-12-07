# Task-based model and engine selection

**Status:** implemented as a small deterministic-first selector and read-only API. This is not a 620-model loader, model benchmark, or hosted inference service.

## API

`GET /api/v1/trading-intelligence/model-selection?task=RISK_SIZING&profile=BALANCED`

Supported tasks: `RISK_SIZING`, `TECHNICAL_SCREENING`, `VOLATILITY_ESTIMATION`, `PORTFOLIO_OPTIMIZATION`, `SYSTEMIC_RISK`, `MULTILINGUAL_EXPLANATION`, and `FRAUD_ANOMALY_RESEARCH`.

Profiles: `FAST`, `BALANCED` (the default **Recommended / Best for Me**), `RESEARCH`, and `OFFLINE`.

The endpoint returns the selected engine family, alternatives, rationale, validation requirements, resource/deployment policy and explicit no-live-trading flag. It performs no inference, data download, account access or trade placement.

## Selection rules

- Risk sizing always selects deterministic rules. A language model must never calculate quantities, margin, Greeks or override risk controls.
- Technical screening uses signal-processing/rule baselines. Tree ensembles remain research alternatives until time-split evidence exists.
- Volatility uses statistical/econometric baselines before GARCH or deep sequence models.
- Portfolio optimization uses constrained operations-research methods with deterministic feasibility checks.
- Causal/graph and Monte Carlo methods remain research paths until identification, calibration and ablation evidence exists.
- Multilingual explanations use evidence-grounded templates without hosted inference. A hosted multilingual LLM is selected only when a server-side provider capability is available and the profile is BALANCED or RESEARCH; this is a routing decision, not proof that a provider is configured or healthy.
- Offline mode never selects remote inference. Failure degrades to templates or unavailable capability, not fabricated output.

## Rationale surface contract (Dec 7)

The selector response now exposes:
- `selection_criteria`: task fit, safety/auditability, quality and calibration evidence, latency/resource footprint, reliability/maintainability, privacy/security, offline/keyless availability, licensing and total cost.
- `profile_tradeoff`: the primary optimization priority and the known compromise for FAST, BALANCED, RESEARCH and OFFLINE.
- `override_policy`: a bounded list of primary/registered alternative engines. This is a visible research choice contract only; it cannot bypass policy/risk controls and is not an execution switch.
- `resource_measurement`: explicit `NOT_MEASURED` with null CPU/RAM/VRAM/latency fields until a reproducible hardware benchmark exists.

The override list is not permission to route financial calculations to generative models. The risk-sizing task remains pinned to the deterministic engine in every profile. Research alternatives require their own validation and integration gates.

## Hardware and cost policy

The profile records the target Windows 11 / i5-12450HX / RTX 4060 8GB / 16GB RAM context, but this selector does not inspect hardware dynamically or load local weights. No client-side model download or inference runtime is required. Cloud inference capacity is not assumed to be free; users/operators must arrange and secure a provider separately. The selector does not claim permanent free hosted inference.

## Evidence and limitations

The unit/API contract tests verify task registration, defaults, profile behavior, hosted-provider gating, offline behavior, unknown-task rejection, deterministic risk boundary, rationale metadata, bounded override choices and honest unmeasured resource fields. No latency, accuracy, calibration, throughput or memory benchmark is claimed. The public API does not accept a caller-declared provider-health flag. Until a server-side provider health/capability registry is integrated, hosted inference remains unavailable through this selector and multilingual explanations degrade to evidence-grounded templates. A future provider router must derive readiness server-side, never from browser input.

The full 32-category taxonomy remains a reference catalogue, not an implementation checklist. This first selector covers only justified task families; computer vision, audio, robotics/control, biological-inspired and other unrelated families remain out of scope unless a concrete FinAI use case is accepted. Trading strategies (trend, pairs, options spreads, arbitrage, etc.) are separate from AI model families.

Literal `stair` and `STAI` remain unresolved separately; `EPO` remains unresolved. No reinterpretation is made here.
