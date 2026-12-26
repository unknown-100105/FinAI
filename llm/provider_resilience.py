"""Dependency-free server-side provider failover primitive.

Adapters are injected by the hosting application; credentials are not stored.
No provider is configured by default. Transport adapters own network timeouts.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from math import isfinite
from threading import RLock
from time import monotonic
from typing import Any, Callable, Mapping


class ProviderUnavailable(RuntimeError):
    """Raised when every configured provider is unavailable or invalid."""


@dataclass
class _Circuit:
    failures: int = 0
    opened_until: float = 0.0
    last_error: str | None = None
    probe_in_flight: bool = False
    request_attempts: int = 0
    successful_responses: int = 0
    total_latency_seconds: float = 0.0
    last_latency_seconds: float | None = None


class ProviderPool:
    """Ordered failover with bounded retries and thread-safe circuit state.

    Registry/circuit mutations are protected by a short-held lock. Provider
    adapters execute outside the lock so a slow network call cannot block
    status reads or registration changes. An invocation uses a snapshot of
    the registered providers; unregistering an adapter does not cancel a
    request already in flight.
    """

    def __init__(self, *, failure_threshold: int = 2, cooldown_seconds: float = 30.0,
                 max_attempts_per_provider: int = 1, max_request_bytes: int = 1_048_576,
                 max_response_bytes: int = 1_048_576, clock: Callable[[], float] = monotonic) -> None:
        if type(failure_threshold) is not int or failure_threshold < 1:
            raise ValueError("failure_threshold must be a positive integer")
        if type(max_attempts_per_provider) is not int or max_attempts_per_provider < 1:
            raise ValueError("max_attempts_per_provider must be a positive integer")
        if isinstance(cooldown_seconds, bool) or not isinstance(cooldown_seconds, (int, float)) or not isfinite(cooldown_seconds) or cooldown_seconds <= 0:
            raise ValueError("cooldown_seconds must be a finite positive number")
        if type(max_request_bytes) is not int or max_request_bytes < 1:
            raise ValueError("max_request_bytes must be a positive integer")
        if type(max_response_bytes) is not int or max_response_bytes < 1:
            raise ValueError("max_response_bytes must be a positive integer")
        if not callable(clock):
            raise TypeError("clock must be callable")
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = float(cooldown_seconds)
        self.max_attempts_per_provider = max_attempts_per_provider
        self.max_request_bytes = max_request_bytes
        self.max_response_bytes = max_response_bytes
        self._clock = clock
        self._lock = RLock()
        self._providers: dict[str, Callable[[Mapping[str, Any]], Mapping[str, Any]]] = {}
        self._circuits: dict[str, _Circuit] = {}

    def register(self, provider_id: str, invoke: Callable) -> None:
        key = str(provider_id).strip()
        if not key or len(key) > 80:
            raise ValueError("provider_id must contain 1–80 characters")
        if not callable(invoke):
            raise TypeError("provider adapter must be callable")
        with self._lock:
            self._providers[key] = invoke
            self._circuits.setdefault(key, _Circuit())

    def unregister(self, provider_id: str) -> None:
        key = str(provider_id)
        with self._lock:
            self._providers.pop(key, None)
            self._circuits.pop(key, None)

    def status(self) -> dict[str, dict[str, Any]]:
        now = self._clock()
        with self._lock:
            return {
                key: {
                    "configured": True,
                    "circuit": (
                        "OPEN" if state.opened_until > now
                        else "HALF_OPEN" if state.probe_in_flight
                        else "CLOSED"
                    ),
                    "consecutive_failures": state.failures,
                    "last_error_type": state.last_error,
                    "request_attempts": state.request_attempts,
                    "successful_responses": state.successful_responses,
                    "failed_responses": state.request_attempts - state.successful_responses,
                    "last_latency_seconds": state.last_latency_seconds,
                    "mean_latency_seconds": (
                        state.total_latency_seconds / state.request_attempts
                        if state.request_attempts else None
                    ),
                }
                for key, state in self._circuits.items()
            }

    def _failure(self, state: _Circuit, exc: Exception, latency: float) -> None:
        with self._lock:
            state.failures += 1
            state.last_error = type(exc).__name__
            state.probe_in_flight = False
            state.total_latency_seconds += latency
            state.last_latency_seconds = latency
            if state.failures >= self.failure_threshold:
                state.opened_until = self._clock() + self.cooldown_seconds

    def _success(self, state: _Circuit, latency: float) -> None:
        with self._lock:
            state.failures = 0
            state.opened_until = 0.0
            state.last_error = None
            state.probe_in_flight = False
            state.successful_responses += 1
            state.total_latency_seconds += latency
            state.last_latency_seconds = latency

    def invoke(self, payload: Mapping[str, Any], *, retry_safe: bool = False,
               validator: Callable[[Mapping[str, Any]], bool] | None = None) -> dict[str, Any]:
        """Fail over in registration order; retry only explicitly safe operations.

        The caller must keep secrets out of payloads and provide adapters that
        enforce transport timeouts, quotas, authentication and backoff.
        """
        if not isinstance(payload, Mapping):
            raise TypeError("payload must be a mapping")
        # Normalize once before any provider is called. This rejects arbitrary
        # objects/non-finite numbers and bounds memory/network work at the
        # adapter boundary; every endpoint receives the same JSON snapshot.
        try:
            request_bytes = json.dumps(
                dict(payload), ensure_ascii=False, allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("provider request must be finite JSON data") from exc
        if len(request_bytes) > self.max_request_bytes:
            raise ValueError("provider request exceeds configured byte limit")
        normalized_payload = json.loads(request_bytes.decode("utf-8"))
        if not isinstance(normalized_payload, dict):
            raise ValueError("provider request must serialize to a JSON object")
        with self._lock:
            now = self._clock()
            available = []
            for key, adapter in self._providers.items():
                circuit = self._circuits.get(key)
                if circuit is None or circuit.opened_until > now:
                    continue
                # Do not reserve half-open probes while merely building the
                # snapshot. A prior provider may succeed and return early;
                # eager reservation would strand later providers in HALF_OPEN.
                available.append((key, adapter, circuit))
            providers = tuple(available)
            configured = bool(self._providers)
        if not configured:
            raise ProviderUnavailable("No inference providers are configured")

        attempts_per_provider = self.max_attempts_per_provider if retry_safe else 1
        attempted: list[str] = []
        for key, adapter, circuit in providers:
            # Claim a half-open probe only when this provider is actually
            # reached. Re-check state under the lock because another request
            # may have opened or reserved the circuit since the snapshot.
            with self._lock:
                if self._circuits.get(key) is not circuit:
                    continue
                now = self._clock()
                if circuit.opened_until > now:
                    continue
                if circuit.failures >= self.failure_threshold:
                    if circuit.probe_in_flight:
                        continue
                    circuit.probe_in_flight = True
            for _ in range(attempts_per_provider):
                attempted.append(key)
                with self._lock:
                    if self._circuits.get(key) is circuit:
                        circuit.request_attempts += 1
                started_at = self._clock()
                try:
                    # Give each endpoint an independent JSON copy. A buggy or hostile
                    # primary adapter must not mutate the request seen by fallback
                    # providers after it fails.
                    adapter_payload = json.loads(request_bytes.decode("utf-8"))
                    result = adapter(adapter_payload)
                    if not isinstance(result, Mapping):
                        raise TypeError("provider response must be an object")
                    try:
                        encoded = json.dumps(
                            result, ensure_ascii=False, allow_nan=False,
                            separators=(",", ":"),
                        ).encode("utf-8")
                    except (TypeError, ValueError) as exc:
                        raise ValueError("provider response must be finite JSON data") from exc
                    if len(encoded) > self.max_response_bytes:
                        raise ValueError("provider response exceeds configured byte limit")
                    normalized_result = json.loads(encoded.decode("utf-8"))
                    if not isinstance(normalized_result, dict):
                        raise TypeError("provider response must serialize to a JSON object")
                    if validator is not None and validator(normalized_result) is not True:
                        raise ValueError("provider response failed validation")
                    if normalized_result.get("error") or normalized_result.get("status") == "error":
                        raise ValueError("provider returned an error response")
                except Exception as exc:
                    self._failure(circuit, exc, max(0.0, self._clock() - started_at))
                    # Do not keep retrying a provider after this failure has
                    # opened its circuit. Fail over immediately instead.
                    with self._lock:
                        circuit_open = circuit.opened_until > self._clock()
                    if circuit_open:
                        break
                    continue
                self._success(circuit, max(0.0, self._clock() - started_at))
                return {"provider_id": key, "result": normalized_result,
                        "attempts": len(attempted),
                        "degraded": bool(attempted and attempted[0] != key)}
        tried = ", ".join(dict.fromkeys(attempted)) or "none; circuits open"
        raise ProviderUnavailable(
            "No configured inference provider returned a valid response "
            f"(attempted: {tried})"
        )
