"""Task-aware FinAI model selection with deterministic-first safety defaults.

This module selects engines, not trading strategies. Hosted inference is optional;
no model weights are downloaded or loaded by the client.
"""
from __future__ import annotations

from typing import Any

PROFILES = {
    "FAST": "Low-resource deterministic and lightweight statistical paths.",
    "BALANCED": "Recommended / Best for Me: deterministic finance core plus optional hosted specialists.",
    "RESEARCH": "Research comparisons and experimental families; never promoted without validation.",
    "OFFLINE": "No remote inference; deterministic and locally available non-generative engines only.",
}

PROFILE_TRADEOFFS = {
    "FAST": {
        "priority": "latency_and_low_resource",
        "tradeoff": "Prefers transparent deterministic baselines; specialist breadth is reduced.",
    },
    "BALANCED": {
        "priority": "reliability_quality_cost",
        "tradeoff": "Uses the smallest justified engine; hosted language generation is optional and server-side.",
    },
    "RESEARCH": {
        "priority": "comparative_evidence",
        "tradeoff": "Exposes research alternatives but does not promote experimental engines to production decisions.",
    },
    "OFFLINE": {
        "priority": "availability_and_privacy",
        "tradeoff": "No remote inference; generated-language capability degrades to evidence-grounded templates.",
    },
}

TASKS: dict[str, dict[str, Any]] = {
    "RISK_SIZING": {
        "primary": "DETERMINISTIC_RULE_ENGINE",
        "alternatives": ["CONVEX_OPTIMIZATION_RESEARCH"],
        "remote_specialist": None,
        "reason": "Money, stop-risk, limits and NO_TRADE decisions must remain deterministic and auditable.",
        "validation": "Exact arithmetic invariants, finite-input validation and fail-closed regression tests.",
    },
    "TECHNICAL_SCREENING": {
        "primary": "SIGNAL_PROCESSING",
        "alternatives": ["STATISTICAL_REGRESSION", "TREE_ENSEMBLE_RESEARCH"],
        "remote_specialist": None,
        "reason": "Indicators and rule screens are reproducible without model downloads or provider keys.",
        "validation": "Chronological fixture tests, next-bar execution assumptions and out-of-sample evaluation.",
    },
    "VOLATILITY_ESTIMATION": {
        "primary": "STATISTICAL_ECONOMETRIC",
        "alternatives": ["REALIZED_VOLATILITY", "GARCH_RESEARCH"],
        "remote_specialist": None,
        "reason": "Use transparent time-series estimators before heavyweight deep models.",
        "validation": "Rolling-origin forecast error and calibration against realized volatility.",
    },
    "FORECASTING": {
        "primary": "STATISTICAL_FORECAST_BASELINE",
        "alternatives": ["ARIMA_GARCH_RESEARCH", "TREE_ENSEMBLE_RESEARCH"],
        "remote_specialist": None,
        "reason": "Start with interpretable time-series baselines; promote complex forecasters only after leakage-safe out-of-sample gains.",
        "validation": "Rolling-origin evaluation, naive/seasonal-naive baselines, chronological holdout, calibration and regime sensitivity.",
    },
    "RETRIEVAL": {
        "primary": "LOCAL_EVIDENCE_RETRIEVAL",
        "alternatives": ["OPTIONAL_SEMANTIC_RERANKING_RESEARCH"],
        "remote_specialist": None,
        "reason": "Keep local lexical evidence retrieval available without hosted inference; optional semantic ranking must demonstrate retrieval gains.",
        "validation": "Recall@k, precision@k, MRR/nDCG, evidence freshness, citation coverage and keyless fallback tests.",
    },
    "PORTFOLIO_OPTIMIZATION": {
        "primary": "OPTIMIZATION_OPERATIONS_RESEARCH",
        "alternatives": ["DETERMINISTIC_RISK_BUDGET", "MONTE_CARLO_RESEARCH"],
        "remote_specialist": None,
        "reason": "Explicit constraints and deterministic feasibility checks are preferable to opaque generation.",
        "validation": "Constraint satisfaction, turnover, stability and stress-case tests.",
    },
    "SYSTEMIC_RISK": {
        "primary": "CAUSAL_AND_GRAPH_RESEARCH",
        "alternatives": ["BAYESIAN_PROBABILISTIC", "MONTE_CARLO_RESEARCH"],
        "remote_specialist": None,
        "reason": "Graph and causal methods remain isolated research until identification and calibration are evidenced.",
        "validation": "Ablations, intervention tests, stability and uncertainty calibration; disabled by default.",
    },
    "MULTILINGUAL_EXPLANATION": {
        "primary": "EVIDENCE_GROUNDED_TEMPLATE",
        "alternatives": ["HOSTED_MULTILINGUAL_LLM"],
        "remote_specialist": "HOSTED_MULTILINGUAL_LLM",
        "reason": "Keyless launch uses verified facts and templates; hosted language generation is optional and never supplies calculations.",
        "validation": "Language-specific finance terminology, groundedness, refusal and numeric consistency tests.",
    },
    "STRATEGY_SUITABILITY": {
        "primary": "DETERMINISTIC_MULTI_FACTOR_RANKER",
        "alternatives": ["LOGISTIC_REGRESSION_RESEARCH", "TREE_ENSEMBLE_RESEARCH"],
        "remote_specialist": None,
        "reason": "Suitability must be explainable from regime, liquidity, costs, horizon and portfolio constraints; ranking never overrides NO_TRADE gates.",
        "validation": "Chronological holdout, rank stability, calibration, turnover-adjusted utility and abstention-rate reporting.",
    },
    "OPTIONS_RISK_ANALYSIS": {
        "primary": "DETERMINISTIC_OPTION_PRICING_AND_GREEKS",
        "alternatives": ["MONTE_CARLO_RESEARCH", "LOCAL_VOLATILITY_RESEARCH"],
        "remote_specialist": None,
        "reason": "Payoff, Greeks and scenario arithmetic are deterministic; unsupported contract conventions must be disclosed rather than guessed.",
        "validation": "Put-call parity, expiry boundaries, finite-difference Greeks and independent reference-value tests.",
    },
    "ARBITRAGE_SCREENING": {
        "primary": "DETERMINISTIC_NET_EDGE_AND_DATA_QUALITY_GATE",
        "alternatives": ["STATISTICAL_BASIS_RESEARCH", "COINTEGRATION_RESEARCH"],
        "remote_specialist": None,
        "reason": "Apparent spreads are not tradable edges until synchronized prices, fees, funding, borrow and execution costs are known.",
        "validation": "Timestamp synchronization, executable bid/ask costs, latency sensitivity, borrow/funding coverage and stale-feed abstention.",
    },
    "BACKTEST_VALIDATION": {
        "primary": "CHRONOLOGICAL_VALIDATION_ENGINE",
        "alternatives": ["BOOTSTRAP_ROBUSTNESS_RESEARCH", "MONTE_CARLO_RESEARCH"],
        "remote_specialist": None,
        "reason": "Temporal leakage controls and explicit holdouts take precedence over model complexity or headline returns.",
        "validation": "No lookahead, expanding/rolling walk-forward, untouched holdout, cost stress and parameter sensitivity.",
    },
    "EVENT_CONTEXT": {
        "primary": "UNAVAILABLE_WITHOUT_CONFIGURED_EVENT_SOURCE",
        "alternatives": ["HOSTED_NEWS_CLASSIFICATION", "FINANCIAL_SENTIMENT_RESEARCH"],
        "remote_specialist": None,
        "reason": "No news or event feed is assumed. The selector must not invent event context or sentiment.",
        "validation": "Point-in-time source provenance, timestamp freshness, language coverage, precision/recall and abstention on missing sources.",
    },
    "FRAUD_ANOMALY_RESEARCH": {
        "primary": "ROBUST_STATISTICAL_ANOMALY",
        "alternatives": ["ISOLATION_FOREST_RESEARCH", "TREE_ENSEMBLE_RESEARCH"],
        "remote_specialist": None,
        "reason": "Small, interpretable statistical baselines precede learned anomaly models.",
        "validation": "Time-split precision/recall, false-positive cost and drift monitoring.",
    },
}


# Model families are deliberately separate from trading strategy identifiers.
# This catalog describes the computational method selected for a task; it does
# not claim that every listed research alternative has been implemented.
ENGINE_FAMILIES = {
    "DETERMINISTIC_RULE_ENGINE": "Non-model intelligence engines",
    "SIGNAL_PROCESSING": "Financial & quantitative / signal processing",
    "STATISTICAL_ECONOMETRIC": "Statistical forecasting",
    "STATISTICAL_FORECAST_BASELINE": "Statistical forecasting",
    "LOCAL_EVIDENCE_RETRIEVAL": "Embedding & Retrieval",
    "OPTIMIZATION_OPERATIONS_RESEARCH": "Optimization & search",
    "CAUSAL_AND_GRAPH_RESEARCH": "Causal AI / graph & network",
    "EVIDENCE_GROUNDED_TEMPLATE": "Language & reasoning (template-based)",
    "DETERMINISTIC_MULTI_FACTOR_RANKER": "Decision intelligence / deterministic scoring",
    "DETERMINISTIC_OPTION_PRICING_AND_GREEKS": "Financial & quantitative",
    "DETERMINISTIC_NET_EDGE_AND_DATA_QUALITY_GATE": "Non-model intelligence engines",
    "CHRONOLOGICAL_VALIDATION_ENGINE": "Digital twin & simulation / financial & quantitative",
    "UNAVAILABLE_WITHOUT_CONFIGURED_EVENT_SOURCE": "NLP & sentiment (source unavailable)",
    "ROBUST_STATISTICAL_ANOMALY": "Anomaly & fraud",
    "HOSTED_MULTILINGUAL_LLM": "Language & reasoning / transformer architectures",
}

ENGINE_EVIDENCE_LEVEL = {
    "DETERMINISTIC_RULE_ENGINE": "IMPLEMENTED_BASELINE",
    "SIGNAL_PROCESSING": "IMPLEMENTED_BASELINE",
    "STATISTICAL_ECONOMETRIC": "PARTIAL_BASELINE",
    "STATISTICAL_FORECAST_BASELINE": "IMPLEMENTED_BASELINE_NOT_PERFORMANCE_VALIDATED",
    "LOCAL_EVIDENCE_RETRIEVAL": "IMPLEMENTED_LEXICAL_BASELINE_OPTIONAL_SEMANTIC",
    "OPTIMIZATION_OPERATIONS_RESEARCH": "RESEARCH_OR_CONSTRAINT_BASELINE",
    "CAUSAL_AND_GRAPH_RESEARCH": "RESEARCH_ONLY",
    "EVIDENCE_GROUNDED_TEMPLATE": "IMPLEMENTED_FALLBACK",
    "DETERMINISTIC_MULTI_FACTOR_RANKER": "IMPLEMENTED_HEURISTIC_NOT_CALIBRATED",
    "DETERMINISTIC_OPTION_PRICING_AND_GREEKS": "IMPLEMENTED_MODEL_ASSUMPTIONS_APPLY",
    "DETERMINISTIC_NET_EDGE_AND_DATA_QUALITY_GATE": "IMPLEMENTED_FAIL_CLOSED_GATE",
    "CHRONOLOGICAL_VALIDATION_ENGINE": "IMPLEMENTED_VALIDATION_TOOL_NOT_PROOF_OF_EDGE",
    "UNAVAILABLE_WITHOUT_CONFIGURED_EVENT_SOURCE": "UNAVAILABLE",
    "ROBUST_STATISTICAL_ANOMALY": "BASELINE_ONLY",
    "HOSTED_MULTILINGUAL_LLM": "OPTIONAL_PROVIDER_DEPENDENT",
}


def select_engine(task: str, profile: str = "BALANCED", *, hosted_provider_available: bool = False) -> dict[str, Any]:
    """Return an explainable selection; unknown tasks fail closed."""
    task_key = str(task).strip().upper()
    profile_key = str(profile).strip().upper()
    # Expose the user-facing name while retaining BALANCED as the stable
    # internal profile key for existing clients and saved configurations.
    if profile_key == "RECOMMENDED":
        profile_key = "BALANCED"
    if profile_key not in PROFILES:
        raise ValueError(f"Unknown model profile: {profile}")
    if task_key not in TASKS:
        raise ValueError(f"Unsupported model-selection task: {task}")
    spec = TASKS[task_key]
    primary = spec["primary"]
    selected = primary
    availability = "LOCAL_DETERMINISTIC_OR_RESEARCH"
    reason = spec["reason"]
    if profile_key == "OFFLINE":
        availability = "OFFLINE_ONLY"
    elif task_key == "EVENT_CONTEXT":
        availability = "SOURCE_UNAVAILABLE"
    elif task_key == "MULTILINGUAL_EXPLANATION" and hosted_provider_available and profile_key in {"BALANCED", "RESEARCH"}:
        selected = spec["remote_specialist"]
        availability = "HOSTED_PROVIDER_AVAILABLE"
        reason += " Hosted generation is used only for wording; deterministic values and policy checks remain authoritative."
    elif task_key == "MULTILINGUAL_EXPLANATION":
        availability = "DEGRADED_TEMPLATE_ONLY"
        reason += " No hosted inference capacity is configured; no AI-generated answer is fabricated."
    elif profile_key == "RESEARCH":
        availability = "RESEARCH_BASELINE_ONLY"
    return {
        "task": task_key,
        "profile": profile_key,
        "profile_label": "Recommended / Best for Me" if profile_key == "BALANCED" else profile_key.title(),
        "selected_engine": selected,
        "engine_family": ENGINE_FAMILIES.get(selected, "UNCLASSIFIED_RESEARCH_ENGINE"),
        "evidence_level": ENGINE_EVIDENCE_LEVEL.get(selected, "NOT_ASSESSED"),
        "model_vs_strategy": {
            "selected_engine_is_computational_family": True,
            "trading_strategy_is_separate_registry": True,
            "strategy_selection_authority": "TRADING_INTELLIGENCE_SUITABILITY_AND_RISK_GATES",
        },
        "availability": availability,
        "primary_engine": primary,
        "alternatives": list(spec["alternatives"]),
        "override_policy": {
            "allowed": True,
            "choices": [primary, *spec["alternatives"]],
            "requires_server_side_validation": True,
            "may_bypass_policy_or_risk_controls": False,
            "note": "This is a visible research/selection override list, not permission to replace deterministic financial controls.",
        },
        "selection_criteria": [
            "task_fit",
            "safety_and_auditability",
            "quality_and_calibration_evidence",
            "latency_and_resource_footprint",
            "reliability_and_maintainability",
            "privacy_and_security",
            "offline_and_keyless_availability",
            "license_and_total_cost",
        ],
        "profile_tradeoff": dict(PROFILE_TRADEOFFS[profile_key]),
        "reason": reason,
        "validation_required": spec["validation"],
        "hardware_policy": {
            "device": "Windows 11 · Intel i5-12450HX · RTX 4060 Laptop 8GB · RAM 16GB",
            "client_model_downloads": False,
            "local_inference_runtime_required": False,
            "remote_inference_optional": True,
            "cpu_fallback": "Deterministic/statistical paths remain available; hosted inference failure degrades to templates or unavailable status.",
        },
        "resource_measurement": {
            "status": "NOT_MEASURED",
            "cpu": None,
            "ram_mb": None,
            "vram_mb": None,
            "latency_ms": None,
            "note": "No hardware benchmark has been run for this selector; null means unknown, not zero.",
        },
        "evidence": "No performance benchmark is asserted by this selector. See repository tests and model/technology decision records.",
        "live_trading_enabled": False,
    }
