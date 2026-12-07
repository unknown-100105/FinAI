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
    "FRAUD_ANOMALY_RESEARCH": {
        "primary": "ROBUST_STATISTICAL_ANOMALY",
        "alternatives": ["ISOLATION_FOREST_RESEARCH", "TREE_ENSEMBLE_RESEARCH"],
        "remote_specialist": None,
        "reason": "Small, interpretable statistical baselines precede learned anomaly models.",
        "validation": "Time-split precision/recall, false-positive cost and drift monitoring.",
    },
}

def select_engine(task: str, profile: str = "BALANCED", *, hosted_provider_available: bool = False) -> dict[str, Any]:
    """Return an explainable selection; unknown tasks fail closed."""
    task_key = str(task).strip().upper()
    profile_key = str(profile).strip().upper()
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
        "primary_engine": primary,
        "alternatives": list(spec["alternatives"]),
        "availability": availability,
        "reason": reason,
        "validation_required": spec["validation"],
        "hardware_policy": {
            "device": "Windows 11 · Intel i5-12450HX · RTX 4060 Laptop 8GB · RAM 16GB",
            "client_model_downloads": False,
            "local_inference_runtime_required": False,
            "remote_inference_optional": True,
            "cpu_fallback": "Deterministic/statistical paths remain available; hosted inference failure degrades to templates or unavailable status.",
        },
        "evidence": "No performance benchmark is asserted by this selector. See repository tests and model/technology decision records.",
        "live_trading_enabled": False,
    }
