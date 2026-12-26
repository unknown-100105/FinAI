"""Task-aware, keyless-first model/engine recommendations.

This module selects an implementation class, not a trading signal and not a
claim that a remote provider is configured. Hosted inference remains optional.
"""
from __future__ import annotations

from typing import Any

PROFILES = {
    "recommended": "Recommended / Best for Me",
    "fast": "Fast / Low-resource",
    "research": "High-accuracy / Research",
    "offline": "Offline-only",
}

# Compatibility aliases for the original lowercase recommendation API.
# Selection policy lives in finai_intelligence.model_selection; this module only
# translates legacy task/profile names and preserves the original response shape.
LEGACY_TASK_TO_CANONICAL = {
    "risk": "RISK_SIZING",
    "volatility": "VOLATILITY_ESTIMATION",
    "forecast": "FORECASTING",
    "retrieval": "RETRIEVAL",
    "explanation": "MULTILINGUAL_EXPLANATION",
    "sentiment": "EVENT_CONTEXT",
    "strategy_suitability": "STRATEGY_SUITABILITY",
    "options": "OPTIONS_RISK_ANALYSIS",
    "arbitrage": "ARBITRAGE_SCREENING",
    "backtest": "BACKTEST_VALIDATION",
    "event_context": "EVENT_CONTEXT",
}

LEGACY_ENGINE_ALIASES = {
    "DETERMINISTIC_RULE_ENGINE": "deterministic_risk_budget",
    "STATISTICAL_ECONOMETRIC": "sample_and_ewma_realized_volatility_estimators",
    "STATISTICAL_FORECAST_BASELINE": "statistical_baseline",
    "LOCAL_EVIDENCE_RETRIEVAL": "hybrid_fts5_faiss",
    "EVIDENCE_GROUNDED_TEMPLATE": "evidence_grounded_response",
    "HOSTED_MULTILINGUAL_LLM": "hosted_multilingual_llm",
    "DETERMINISTIC_MULTI_FACTOR_RANKER": "deterministic_multi_factor_ranker",
    "DETERMINISTIC_OPTION_PRICING_AND_GREEKS": "deterministic_option_payoff_and_greeks",
    "DETERMINISTIC_NET_EDGE_AND_DATA_QUALITY_GATE": "deterministic_executable_net_edge_gate",
    "CHRONOLOGICAL_VALIDATION_ENGINE": "chronological_backtest_validation",
    "UNAVAILABLE_WITHOUT_CONFIGURED_EVENT_SOURCE": "unavailable",
}

LEGACY_MODEL_FAMILY_ALIASES = {
    "Statistical forecasting": "Statistical Forecasting",
}

LEGACY_TASK_PURPOSES = {
    "risk": "Position sizing, limits and fail-closed risk decisions",
    "volatility": "Descriptive sample volatility and optional one-step EWMA conditional volatility",
    "forecast": "Simple time-series baseline and walk-forward evaluation",
    "retrieval": "Local lexical retrieval with optional semantic ranking",
    "explanation": "Explain deterministic outputs with cited evidence",
    "sentiment": "News/event sentiment only from configured, timestamped sources",
    "strategy_suitability": "Rank strategies by regime, horizon, liquidity, costs and portfolio constraints",
    "options": "Payoff, Greeks and scenario analysis under explicit contract assumptions",
    "arbitrage": "Screen basis, funding and cross-venue spreads after executable costs",
    "backtest": "Reproducible simulation with costs and temporal leakage controls",
    "event_context": "Point-in-time news and event context",
}


def recommend_engine(
    task: str,
    profile: str = "recommended",
    *,
    hosted_inference_available: bool = False,
) -> dict[str, Any]:
    """Compatibility response backed by the authoritative model selector.

    The historical lowercase endpoint is retained for existing clients, but
    task policy, profile tradeoffs and engine selection are delegated to the
    canonical selector. The legacy engine string is a presentation alias only.
    """
    from finai_intelligence.model_selection import select_engine

    task_key = str(task).strip().lower()
    profile_key = str(profile).strip().lower()
    if task_key not in LEGACY_TASK_TO_CANONICAL:
        raise ValueError(f"Unsupported task: {task_key}")
    if profile_key not in PROFILES:
        raise ValueError(f"Unsupported profile: {profile_key}")
    if type(hosted_inference_available) is not bool:
        raise ValueError("hosted_inference_available must be a boolean")

    canonical_task = LEGACY_TASK_TO_CANONICAL[task_key]
    decision = select_engine(
        canonical_task,
        profile_key.upper(),
        hosted_provider_available=hosted_inference_available,
    )
    canonical_engine = decision["selected_engine"]
    availability = decision["availability"]
    if availability == "OFFLINE_ONLY":
        legacy_availability = "OFFLINE_ONLY"
    elif availability == "DEGRADED_TEMPLATE_ONLY":
        legacy_availability = "DEGRADED_TEMPLATE_ONLY"
    elif availability == "SOURCE_UNAVAILABLE" or canonical_engine.startswith("UNAVAILABLE_"):
        legacy_availability = "UNAVAILABLE"
    elif availability == "RESEARCH_BASELINE_ONLY":
        legacy_availability = "RESEARCH_BASELINE_ONLY"
    else:
        legacy_availability = "READY"

    degraded = (
        availability in {"DEGRADED_TEMPLATE_ONLY", "SOURCE_UNAVAILABLE"}
        or canonical_engine.startswith("UNAVAILABLE_")
    )
    return {
        "task": task_key,
        "profile": profile_key,
        "profile_label": PROFILES[profile_key],
        "status": "DEGRADED_NO_PROVIDER" if degraded else "RECOMMENDED",
        "availability": legacy_availability,
        "selected_engine": LEGACY_ENGINE_ALIASES.get(canonical_engine, canonical_engine.lower()),
        "model_family": LEGACY_MODEL_FAMILY_ALIASES.get(decision["engine_family"], decision["engine_family"]),
        "purpose": LEGACY_TASK_PURPOSES[task_key],
        "alternative": "; ".join(decision["alternatives"]),
        "reason": decision["reason"],
        "hosted_inference_available": hosted_inference_available,
        # A grounded template keeps explanations useful without hosted inference.
        # The compatibility field therefore means required for any usable result,
        # not merely available as an optional wording specialist.
        "hosted_inference_required": False,
        "hosted_inference_used": canonical_engine == "HOSTED_MULTILINGUAL_LLM",
        "remote_data_consent_required": canonical_engine == "HOSTED_MULTILINGUAL_LLM",
        "external_event_source_required": task_key in {"sentiment", "event_context"},
        "weights_downloaded_to_client": False,
        "benchmark_evidence": decision["resource_measurement"]["status"],
        "limitations": [
            "Recommendation metadata is not a model benchmark or proof of provider health.",
            "Research models require leakage-safe walk-forward and holdout evaluation before promotion.",
        ],
        "canonical_selection": decision,
    }


# Reference taxonomy supplied for FinAI. This is a decision catalogue, not a
# dependency manifest: only justified families are implemented or promoted.
MODEL_TAXONOMY = [
    ("Language & Reasoning", "conditional", "Evidence-grounded explanations; hosted LLM inference is optional and currently unavailable by default."),
    ("Transformer architectures", "research_candidate", "Consider only for a demonstrated sequence or language task; no client-side weights."),
    ("Classical ML", "research_candidate", "Tree ensembles and linear models require leakage-safe comparison against baselines."),
    ("Deep Learning", "research_candidate", "CNN/RNN/LSTM/GRU are not promoted without out-of-sample evidence and resource measurements."),
    ("Sequential & Time-Series", "selected_baseline", "Chronological baselines and walk-forward evaluation are appropriate for market data."),
    ("Statistical Forecasting", "selected_baseline", "Interpretable baselines precede ARIMA/SARIMA/GARCH complexity."),
    ("Graph & Network", "research_only", "Portfolio exposure and network stress are research surfaces; no discovered graph is assumed."),
    ("Causal AI", "research_only", "SCM/counterfactual work must remain isolated until identification and validation are credible."),
    ("Bayesian & Probabilistic", "research_candidate", "Useful for uncertainty and scenario distributions; calibration evidence is required."),
    ("Reinforcement Learning", "out_of_scope_live", "Research/simulation only; never controls live execution."),
    ("Multi-Agent", "not_applicable", "No demonstrated need for autonomous agent coordination in the deterministic core."),
    ("Anomaly & Fraud", "research_candidate", "Potential data-quality and fraud triage; requires labelled evaluation data."),
    ("Clustering & Unsupervised", "research_candidate", "Potential regime grouping; clusters are not trade signals by themselves."),
    ("Dimensionality Reduction & Representation", "conditional", "Used only where retrieval or measured feature compression needs it."),
    ("Generative AI", "conditional", "Optional server-side explanation; not a source of prices, risk arithmetic or guaranteed signals."),
    ("Computer Vision", "not_applicable", "No chart-image/OCR feature is required for the core trading workflow."),
    ("Speech & Audio", "not_applicable", "No speech interface is in the agreed core scope."),
    ("Multimodal", "not_applicable", "No validated multimodal financial input requirement."),
    ("Embedding & Retrieval", "selected", "FTS5 is the keyless base; FAISS/embeddings are optional and provenance remains explicit."),
    ("Memory & Knowledge", "selected", "Local persisted user data and provenance-backed knowledge are useful; no opaque model memory."),
    ("Optimization & Search", "research_candidate", "Portfolio optimization is constrained research, not an order authority."),
    ("Robotics & Control", "not_applicable", "No physical control system exists in FinAI."),
    ("Symbolic & Logic", "selected", "Deterministic policy, validation and risk guardrails are required."),
    ("Decision Intelligence", "selected", "Suitability, abstention and risk-budget decisions are core product behavior."),
    ("Game Theory", "research_candidate", "Market interaction models are optional research, not needed for baseline workflows."),
    ("Digital Twin & Simulation", "research_only", "Stress simulations are assumption-driven and must not be presented as forecasts."),
    ("Financial & Quantitative", "selected", "Deterministic finance, options, portfolio and backtest mathematics are core."),
    ("Biological-Inspired", "not_applicable", "No concrete FinAI use case justifies biologically inspired algorithms."),
    ("Self-Learning & Adaptive", "out_of_scope_auto", "No online self-modification or unreviewed strategy promotion."),
    ("AI Architecture & Intelligence Frameworks", "conditional", "Provider orchestration is optional; no hosted capacity is assumed."),
    ("Non-model Intelligence Engines", "selected", "Deterministic calculators, policy and risk engines are preferred for high-stakes arithmetic."),
    ("Meta-intelligence", "research_candidate", "Model selection is a bounded recommendation policy, not autonomous self-rewriting."),
]


# Explicit model-family inventory requested for FinAI. This is deliberately
# separate from the 32 broad intelligence categories above. Catalogue status
# never implies weights, adapters, provider access or benchmark validation.
MODEL_FAMILY_CATALOG = [
    ("LLM", "partial_foundation", "General language generation; registry/gateway foundations exist, but provider readiness and end-to-end quality are not established."),
    ("SLM", "catalogue_only", "Small language models for low-resource local or edge tasks; concrete versioned candidates and measurements are pending."),
    ("VLM", "research_only", "Vision-language models for charts and financial documents; no production visual ingestion pipeline is established."),
    ("MLLM", "research_only", "Multimodal language models; no validated multimodal runtime is established."),
    ("LRM", "candidate_only", "Large reasoning models; candidate registry/specification is not proof of runtime integration or reasoning quality."),
    ("MoE", "catalogue_only", "Mixture-of-experts architectures; no integrated MoE runtime is established."),
    ("Finance-domain LLM", "partial_foundation", "Finance-specific model registry and training foundations exist; reproducible quality and deployment evidence remain pending."),
    ("Multilingual LLM", "partial_foundation", "Five-language baseline and routing foundations exist; language-wise end-to-end evaluation remains pending."),
    ("Code LLM", "developer_tooling_only", "Coding assistants are developer tools, not FinAI financial inference dependencies."),
    ("Encoder-only language models", "catalogue_only", "BERT-family classification/embedding candidates; no selected validated model is asserted."),
    ("Encoder-decoder language models", "catalogue_only", "T5/FLAN-T5-style text transformation candidates; no selected validated model is asserted."),
    ("Embedding models", "partial_foundation", "Embedding adapter/registry and FAISS retrieval foundations exist; selected model is not enabled by default and must be benchmarked."),
    ("Reranker models", "partial_foundation", "Reranker registry/specialist interface exists; production adapter and measured retrieval improvement remain pending."),
    ("Transformer sequence models", "research_candidate", "Evaluate only against chronological statistical baselines."),
    ("SSM / Mamba", "research_only", "Sequence state-space alternatives; no integrated or benchmarked FinAI runtime is established."),
    ("RNN / LSTM / GRU / CNN", "research_candidate", "Deep-learning candidates require task-specific holdout gains and resource evidence."),
    ("Classical ML models", "research_candidate", "Tree ensembles, linear models and SVM candidates require leakage-safe comparisons."),
    ("Statistical/econometric models", "partial_baseline", "Descriptive volatility and selected statistical foundations exist; forecasting quality and calibration are not claimed."),
    ("Time-series foundation models", "catalogue_only", "Chronos, TimeGPT, PatchTST, TFT, N-BEATS and N-HiTS are candidates only; licensing, hosting and benchmark decisions pending."),
    ("Graph neural networks", "research_only", "GCN, GAT, GraphSAGE, TGN and TGAT are research candidates, not validated production predictors."),
    ("Causal models / SCM", "research_only", "Causal/counterfactual prototypes exist; identification and causal-effect validation remain pending."),
    ("Bayesian/probabilistic models", "research_candidate", "Require calibrated uncertainty and proper scoring evaluation."),
    ("Reinforcement learning models", "research_only", "Simulation and offline evaluation only; no live trading authority."),
    ("Multi-agent models", "research_only", "Agent collaboration is a research track; scalable SwarmTrade runtime is not established."),
    ("World models", "research_only", "No learned market environment transition model or calibrated world simulator is established."),
    ("Anomaly detection models", "partial_baseline", "Robust statistical anomaly baseline exists; labelled fraud/anomaly ML validation remains pending."),
    ("Generative models", "partial_foundation", "Optional grounded language generation foundations exist; not a financial source of truth."),
    ("Computer vision models", "not_implemented", "OCR, chart vision and document visual understanding are not established end-to-end."),
    ("Speech/audio models", "not_implemented", "Voice input/output is not part of the verified core runtime."),
    ("Neuro-symbolic models", "research_candidate", "Combine deterministic policy/rules and learned components only with measurable task need."),
    ("Self-learning/adaptive models", "research_only", "No autonomous online model or strategy self-modification is permitted."),
]


def model_taxonomy() -> dict[str, Any]:
    """Return the complete reference catalogue with explicit scope boundaries."""
    return {
        "catalogue_only": True,
        "implementation_rule": "Select the smallest justified set; catalogue membership is not an implementation claim.",
        "categories": [
            {"category": name, "status": status, "rationale": rationale}
            for name, status, rationale in MODEL_TAXONOMY
        ],
        "model_families": [
            {"family": name, "status": status, "rationale": rationale}
            for name, status, rationale in MODEL_FAMILY_CATALOG
        ],
        "unresolved_terms": {
            "stair": "Preserved literally; likely paper-faithful STAIR research scope, not confirmed.",
            "STAI": "Unresolved; not silently renamed.",
            "EPO": "Unresolved; equity, IPO and options are separate scopes.",
        },
    }
