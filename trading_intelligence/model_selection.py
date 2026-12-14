"""Evidence-conscious task/model routing for FinAI.

This selector chooses an execution *class*, not a trading strategy and not a
specific hosted model. Deterministic financial calculations never depend on an
LLM. Hosted inference is optional and unavailable unless a server-side provider
is configured and healthy; no local model download is required.
"""
from __future__ import annotations

from typing import Any

PROFILES = {
    "recommended": {"label": "Recommended / Best for Me", "max_remote_latency_ms": 8000,
                    "allow_remote_inference": True, "prefer_deterministic": True},
    "fast": {"label": "Fast / Low-resource", "max_remote_latency_ms": 2500,
             "allow_remote_inference": False, "prefer_deterministic": True},
    "research": {"label": "High-accuracy / Research", "max_remote_latency_ms": 30000,
                 "allow_remote_inference": True, "prefer_deterministic": False},
    "offline": {"label": "Offline-only", "max_remote_latency_ms": 0,
                "allow_remote_inference": False, "prefer_deterministic": True},
}

# Keep this compact: entries are justified by actual FinAI tasks, not by a
# requirement to instantiate every item in the 32-category reference catalog.
TASK_ROUTES = {
    "risk_sizing": {"engine": "deterministic_risk_engine", "family": "rule_based",
                    "remote_required": False, "local_weights_required": False},
    "options_greeks": {"engine": "black_scholes_merton", "family": "financial_quantitative",
                       "remote_required": False, "local_weights_required": False},
    "backtesting": {"engine": "chronological_simulator", "family": "financial_quantitative",
                    "remote_required": False, "local_weights_required": False},
    "market_regime": {"engine": "statistical_features", "family": "statistical_time_series",
                      "remote_required": False, "local_weights_required": False},
    "forecast_research": {"engine": "provider_selected_forecaster", "family": "forecast_ensemble",
                          "remote_required": True, "local_weights_required": False},
    "document_explanation": {"engine": "hosted_multilingual_reasoner", "family": "language_reasoning",
                             "remote_required": True, "local_weights_required": False},
    "news_sentiment": {"engine": "hosted_source_grounded_nlp", "family": "nlp_sentiment",
                       "remote_required": True, "local_weights_required": False},
}

def select_execution(task: str, profile: str = "recommended", *,
                     provider_healthy: bool = False,
                     hardware: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return a transparent route or an explicit degraded/unavailable state."""
    if profile not in PROFILES:
        raise ValueError("Unknown profile; choose recommended, fast, research, or offline.")
    if task not in TASK_ROUTES:
        raise ValueError("Unknown task; no implicit model fallback is permitted.")
    selected = PROFILES[profile]
    route = TASK_ROUTES[task]
    hardware = hardware or {}
    remote_allowed = bool(selected["allow_remote_inference"] and provider_healthy)
    if route["remote_required"] and not remote_allowed:
        status, engine = "UNAVAILABLE", None
        reason = ("No healthy server-side inference provider is configured."
                  if selected["allow_remote_inference"]
                  else "Selected profile disables remote inference.")
    else:
        status = "READY"
        engine = route["engine"]
        reason = ("Deterministic calculation; model inference is not used."
                  if not route["remote_required"]
                  else "Remote inference permitted; provider health is caller-supplied.")
    return {
        "task": task, "profile": profile, "profile_label": selected["label"],
        "status": status, "engine": engine, "model_family": route["family"],
        "remote_inference": bool(route["remote_required"] and status == "READY"),
        "local_weights_required": False,
        "hardware_constraints": {
            "gpu_vram_gb": hardware.get("gpu_vram_gb"),
            "system_ram_gb": hardware.get("system_ram_gb"),
            "cpu": hardware.get("cpu"),
            "note": "Client hardware does not host inference weights in cloud-first mode."
        },
        "reason": reason,
        "limitations": [
            "Provider health is not independently probed by this pure selector.",
            "No model accuracy, latency, cost or benchmark is asserted here.",
            "A READY route is not evidence that a live data feed exists."
        ],
    }
