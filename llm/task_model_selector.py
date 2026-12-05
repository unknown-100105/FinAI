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
