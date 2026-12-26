"""Task-aware, keyless-first model/engine recommendations.

This module selects an implementation class, not a trading signal and not a
claim that a remote provider is configured. Hosted inference remains optional.
"""
from __future__ import annotations

from typing import Any

PROFILES = {
    "recommended": "Balanced / Recommended",
    "fast": "Fast / Low-resource",
    "research": "High-accuracy / Research",
    "offline": "Offline-only",
}

# The taxonomy is deliberately broader than the installed runtime. Only
# deterministic and lightweight statistical paths are recommended by default.
TASKS: dict[str, dict[str, Any]] = {
    "risk": {
        "engine": "deterministic_risk_budget",
        "family": "Non-model Intelligence Engines",
        "purpose": "Position sizing, limits and fail-closed risk decisions",
        "alternative": "Monte Carlo scenario analysis (research only)",
        "hosted_required": False,
        "reason": "Risk arithmetic must be reproducible and must not depend on an LLM.",
    },
    "volatility": {
        "engine": "sample_and_ewma_realized_volatility_estimators",
        "family": "Statistical Forecasting",
        "purpose": "Descriptive sample volatility and optional one-step EWMA conditional volatility",
        "alternative": "GARCH after chronological holdout, parameter sensitivity and calibration checks",
        "hosted_required": False,
        "reason": "The sample estimator is the transparent baseline; EWMA is an explicit fixed-decay alternative. Neither is calibrated risk or alpha without out-of-sample evidence.",
    },
    "forecast": {
        "engine": "statistical_baseline",
        "family": "Statistical Forecasting",
        "purpose": "Simple time-series baseline and walk-forward evaluation",
        "alternative": "ARIMA/GARCH or tree ensemble after leakage-safe benchmark",
        "hosted_required": False,
        "reason": "Start with interpretable baselines; promote complex models only on measured out-of-sample gains.",
    },
    "retrieval": {
        "engine": "hybrid_fts5_faiss",
        "family": "Embedding & Retrieval",
        "purpose": "Local lexical retrieval with optional semantic ranking",
        "alternative": "Hosted reranker when configured and cost-approved",
        "hosted_required": False,
        "reason": "Evidence retrieval remains useful without remote model capacity.",
    },
    "explanation": {
        "engine": "evidence_grounded_response",
        "family": "Language & Reasoning",
        "purpose": "Explain deterministic outputs with cited evidence",
        "alternative": "Server-side specialist LLM when configured",
        "hosted_required": True,
        "reason": "Do not fabricate generated explanations when no inference provider is available.",
    },
    "sentiment": {
        "engine": "provider_required",
        "family": "NLP & Sentiment",
        "purpose": "News/event sentiment only from configured, timestamped sources",
        "alternative": "No sentiment input; abstain from event-driven claims",
        "hosted_required": True,
        "reason": "No news feed or inference provider is assumed in keyless mode.",
    },

    "strategy_suitability": {
        "engine": "deterministic_multi_factor_ranker",
        "family": "Decision Intelligence",
        "purpose": "Rank strategies by regime, horizon, liquidity, costs and portfolio constraints",
        "alternative": "Logistic regression or tree ensemble after chronological calibration",
        "hosted_required": False,
        "reason": "A transparent ranker may prioritize candidates, but cannot override data-quality, risk-budget or NO_TRADE gates.",
    },
    "options": {
        "engine": "deterministic_option_payoff_and_greeks",
        "family": "Financial & Quantitative",
        "purpose": "Payoff, Greeks and scenario analysis under explicit contract assumptions",
        "alternative": "Monte Carlo or volatility-surface research after independent validation",
        "hosted_required": False,
        "reason": "Option arithmetic and expiry payoff must remain reproducible; unsupported margin and settlement conventions must remain unknown.",
    },
    "arbitrage": {
        "engine": "deterministic_executable_net_edge_gate",
        "family": "Non-model Intelligence Engines",
        "purpose": "Screen basis, funding and cross-venue spreads after executable costs",
        "alternative": "Cointegration and statistical basis research",
        "hosted_required": False,
        "reason": "No arbitrage edge is actionable without synchronized quotes, fees, borrow/funding and latency assumptions.",
    },
    "backtest": {
        "engine": "chronological_backtest_validation",
        "family": "Digital Twin & Simulation",
        "purpose": "Reproducible simulation with costs and temporal leakage controls",
        "alternative": "Bootstrap and Monte Carlo robustness research",
        "hosted_required": False,
        "reason": "Temporal validation and explicit holdouts are more important than model complexity or headline returns.",
    },
    "event_context": {
        "engine": "unavailable_without_timestamped_event_source",
        "family": "NLP & Sentiment",
        "purpose": "Point-in-time news and event context",
        "alternative": "Abstain from event-driven claims",
        "hosted_required": True,
        "reason": "No event feed or hosted inference is assumed; missing sources must not be replaced with invented sentiment.",
    },
}

def recommend_engine(task: str, profile: str = "recommended", *,
                     hosted_inference_available: bool = False) -> dict[str, Any]:
    task_key = str(task).strip().lower()
    profile_key = str(profile).strip().lower()
    if task_key not in TASKS:
        raise ValueError(f"Unsupported task: {task_key}")
    if profile_key not in PROFILES:
        raise ValueError(f"Unsupported profile: {profile_key}")

    spec = TASKS[task_key]
    unavailable = spec["hosted_required"] and not hosted_inference_available
    if profile_key == "offline" and spec["hosted_required"]:
        unavailable = True
    engine = "unavailable" if unavailable else spec["engine"]
    status = "DEGRADED_NO_PROVIDER" if unavailable else "RECOMMENDED"
    if profile_key == "fast" and task_key == "forecast":
        engine = "statistical_baseline"
    if profile_key == "research" and task_key == "forecast":
        engine = "benchmark_candidates_not_auto_promoted"
    if unavailable:
        engine = "unavailable"

    return {
        "task": task_key,
        "profile": profile_key,
        "profile_label": PROFILES[profile_key],
        "status": status,
        "availability": ("OFFLINE_ONLY" if profile_key == "offline" else "DEGRADED_TEMPLATE_ONLY" if unavailable and task_key == "explanation" else "UNAVAILABLE" if unavailable else "READY"),
        "selected_engine": engine,
        "model_family": spec["family"],
        "purpose": spec["purpose"],
        "alternative": spec["alternative"],
        "reason": spec["reason"],
        "hosted_inference_available": bool(hosted_inference_available),
        "hosted_inference_required": bool(spec["hosted_required"]),
        "weights_downloaded_to_client": False,
        "benchmark_evidence": "NOT_MEASURED",
        "limitations": [
            "Recommendation metadata is not a model benchmark or proof of provider health.",
            "Research models require leakage-safe walk-forward and holdout evaluation before promotion.",
        ],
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
