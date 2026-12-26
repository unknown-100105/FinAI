"""Adaptive Model Intelligence and Orchestration (AMIO) policy boundary.

AMIO combines the authoritative task selector with an explicitly injected
provider pool. It does not create credentials, probe/bill providers, download
weights, or grant trading authority. Provider status is advisory configuration
state; actual invocation still validates bounded JSON responses in ProviderPool.
"""
from __future__ import annotations

from typing import Any, Mapping

from .model_selection import select_engine

REMOTE_ENGINE = "HOSTED_MULTILINGUAL_LLM"


class AMIO:
    """Deterministic-first routing facade with optional provider failover.

    The provider pool is injected by the hosting application. An absent pool
    means keyless operation. The facade exposes a route decision separately
    from inference so callers can inspect policy before sending data remotely.
    """

    def __init__(self, provider_pool: Any | None = None) -> None:
        self._provider_pool = provider_pool

    def _eligible_provider_ids(self) -> list[str]:
        if self._provider_pool is None:
            return []
        status = self._provider_pool.status()
        if not isinstance(status, Mapping):
            return []
        eligible: list[str] = []
        for provider_id, item in status.items():
            if not isinstance(provider_id, str) or not isinstance(item, Mapping):
                continue
            # CLOSED is the only state considered ready without a recovery
            # probe. HALF_OPEN is a single-probe state and must not be advertised
            # as generally healthy to a selector.
            if item.get("configured") is True and item.get("circuit") == "CLOSED":
                eligible.append(provider_id)
        return eligible

    def route(self, task: str, profile: str = "RECOMMENDED") -> dict[str, Any]:
        """Return a policy decision and provider eligibility without inference."""
        eligible = self._eligible_provider_ids()
        decision = select_engine(
            task,
            profile,
            hosted_provider_available=bool(eligible),
        )
        return {
            **decision,
            "orchestrator": "AMIO",
            "provider_eligibility": {
                "status": "CONFIGURED_CIRCUIT_CLOSED" if eligible else "NO_ELIGIBLE_PROVIDER",
                "eligible_provider_ids": eligible,
                "is_live_health_proof": False,
                "note": (
                    "Circuit state is local process metadata, not an authenticated "
                    "health check, quota guarantee, or model-quality assessment."
                ),
            },
            "remote_data_consent_required": decision["selected_engine"] == REMOTE_ENGINE,
            "inference_performed": False,
        }

    def invoke(
        self,
        task: str,
        payload: Mapping[str, Any],
        *,
        profile: str = "RECOMMENDED",
        validator=None,
        retry_safe: bool = False,
        remote_data_consent: bool = False,
    ) -> dict[str, Any]:
        """Invoke an eligible provider only for an explicitly remote task.

        Remote transfer is denied unless the caller supplies the literal boolean
        True for this invocation. Consent is per-call, is not persisted, and is
        not a substitute for showing the user which provider and data will be
        sent. Callers must still minimize payloads and keep secrets out of them.
        Trading/risk tasks are never routed to this provider pool by this method.
        """
        decision = self.route(task, profile)
        if decision["selected_engine"] != REMOTE_ENGINE:
            raise ValueError("AMIO selected a non-remote engine; provider invocation is not permitted.")
        if remote_data_consent is not True:
            raise PermissionError(
                "Explicit remote_data_consent=True is required before AMIO sends payload data to a hosted provider."
            )
        if self._provider_pool is None or not decision["provider_eligibility"]["eligible_provider_ids"]:
            raise RuntimeError("No eligible inference provider is configured.")
        result = self._provider_pool.invoke(
            payload,
            retry_safe=retry_safe,
            validator=validator,
        )
        return {
            "orchestrator": "AMIO",
            "task": decision["task"],
            "profile": decision["profile"],
            "provider_id": result["provider_id"],
            "result": result["result"],
            "attempts": result["attempts"],
            "degraded": result["degraded"],
            "remote_data_consent": "GRANTED_FOR_THIS_INVOCATION",
            "live_trading_enabled": False,
        }
