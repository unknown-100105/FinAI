import threading
from collections import UserDict

import pytest

from llm.provider_resilience import ProviderPool, ProviderUnavailable


def test_pool_fails_over_after_provider_error_and_reports_degraded():
    pool = ProviderPool(failure_threshold=1)
    pool.register("primary", lambda payload: (_ for _ in ()).throw(TimeoutError()))
    pool.register("secondary", lambda payload: {"text": "verified response"})
    result = pool.invoke({"prompt": "safe"})
    assert result["provider_id"] == "secondary"
    assert result["degraded"] is True
    assert result["result"]["text"] == "verified response"
    assert pool.status()["primary"]["circuit"] == "OPEN"


def test_open_circuit_is_skipped_until_cooldown_expires():
    now = [10.0]
    pool = ProviderPool(failure_threshold=1, cooldown_seconds=5, clock=lambda: now[0])
    calls = []
    pool.register("primary", lambda payload: calls.append("primary") or {"error": "quota"})
    pool.register("secondary", lambda payload: calls.append("secondary") or {"text": "ok"})
    pool.invoke({})
    assert calls == ["primary", "secondary"]
    calls.clear()
    pool.invoke({})
    assert calls == ["secondary"]
    now[0] += 6
    calls.clear()
    pool.invoke({})
    assert calls == ["primary", "secondary"]


def test_retry_is_opt_in_and_limited_to_retry_safe_calls():
    attempts = []

    def flaky(payload):
        attempts.append(1)
        if len(attempts) == 1:
            raise TimeoutError()
        return {"text": "ok"}

    pool = ProviderPool(failure_threshold=3, max_attempts_per_provider=2)
    pool.register("p", flaky)
    with pytest.raises(ProviderUnavailable):
        pool.invoke({})
    assert len(attempts) == 1
    assert pool.invoke({}, retry_safe=True)["provider_id"] == "p"
    assert len(attempts) == 2


def test_invalid_responses_fail_closed_and_no_provider_is_explicit():
    with pytest.raises(ProviderUnavailable, match="No inference providers"):
        ProviderPool().invoke({})
    pool = ProviderPool(failure_threshold=1)
    pool.register("bad", lambda payload: {"text": ""})
    with pytest.raises(ProviderUnavailable, match="valid response"):
        pool.invoke({}, validator=lambda result: bool(result.get("text")))


@pytest.mark.parametrize("cooldown", [0, -1, float("nan"), float("inf"), True])
def test_invalid_cooldown_is_rejected(cooldown):
    with pytest.raises(ValueError):
        ProviderPool(cooldown_seconds=cooldown)


def test_unregister_during_inflight_call_does_not_corrupt_circuit_state():
    entered = threading.Event()
    release = threading.Event()
    pool = ProviderPool()

    def slow_adapter(payload):
        entered.set()
        assert release.wait(timeout=2)
        return {"text": "completed"}

    pool.register("slow", slow_adapter)
    results = []
    errors = []

    def invoke():
        try:
            results.append(pool.invoke({}))
        except Exception as exc:  # surfaced to the test thread
            errors.append(exc)

    worker = threading.Thread(target=invoke)
    worker.start()
    assert entered.wait(timeout=2)
    pool.unregister("slow")
    assert pool.status() == {}
    release.set()
    worker.join(timeout=2)

    assert not worker.is_alive()
    assert errors == []
    assert results[0]["provider_id"] == "slow"
    assert results[0]["result"]["text"] == "completed"
    assert pool.status() == {}


def test_concurrent_registry_changes_and_status_reads_are_safe():
    pool = ProviderPool()
    failures = []

    def mutate():
        try:
            for index in range(200):
                key = f"provider-{index % 7}"
                pool.register(key, lambda payload: {"text": "ok"})
                pool.status()
                if index % 2:
                    pool.unregister(key)
        except Exception as exc:
            failures.append(exc)

    workers = [threading.Thread(target=mutate) for _ in range(4)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=3)

    assert all(not worker.is_alive() for worker in workers)
    assert failures == []
    assert set(pool.status()).issubset({f"provider-{index}" for index in range(7)})

def test_retry_stops_when_failure_opens_provider_circuit_and_fails_over():
    calls = []
    pool = ProviderPool(failure_threshold=1, max_attempts_per_provider=4)

    def failing_primary(payload):
        calls.append("primary")
        raise TimeoutError("provider unavailable")

    pool.register("primary", failing_primary)
    pool.register("secondary", lambda payload: calls.append("secondary") or {"text": "ok"})
    result = pool.invoke({}, retry_safe=True)

    assert result["provider_id"] == "secondary"
    assert result["attempts"] == 2
    assert calls == ["primary", "secondary"]
    assert pool.status()["primary"]["circuit"] == "OPEN"


def test_half_open_circuit_allows_only_one_concurrent_probe():
    now = [10.0]
    entered = threading.Event()
    release = threading.Event()
    calls = []
    pool = ProviderPool(failure_threshold=1, cooldown_seconds=5, clock=lambda: now[0])

    def primary(payload):
        calls.append("primary")
        if len(calls) == 1:
            raise TimeoutError("initial outage")
        entered.set()
        assert release.wait(timeout=2)
        return {"text": "recovered"}

    pool.register("primary", primary)
    pool.register("secondary", lambda payload: calls.append("secondary") or {"text": "fallback"})
    assert pool.invoke({})["provider_id"] == "secondary"
    now[0] += 6

    first_result = []
    worker = threading.Thread(target=lambda: first_result.append(pool.invoke({})))
    worker.start()
    assert entered.wait(timeout=2)
    assert pool.status()["primary"]["circuit"] == "HALF_OPEN"

    # A second request must not race the in-flight recovery probe.
    second = pool.invoke({})
    assert second["provider_id"] == "secondary"
    assert calls.count("primary") == 2  # initial failure + one probe only

    release.set()
    worker.join(timeout=2)
    assert not worker.is_alive()
    assert first_result[0]["provider_id"] == "primary"
    assert pool.status()["primary"]["circuit"] == "CLOSED"


def test_failed_half_open_probe_reopens_circuit_and_fails_over():
    now = [0.0]
    calls = []
    pool = ProviderPool(failure_threshold=1, cooldown_seconds=3, clock=lambda: now[0])

    def unhealthy(payload):
        calls.append("primary")
        raise TimeoutError("still unavailable")

    pool.register("primary", unhealthy)
    pool.register("secondary", lambda payload: calls.append("secondary") or {"text": "ok"})
    assert pool.invoke({})["provider_id"] == "secondary"
    now[0] += 4
    assert pool.invoke({})["provider_id"] == "secondary"
    assert calls == ["primary", "secondary", "primary", "secondary"]
    assert pool.status()["primary"]["circuit"] == "OPEN"

def test_unreached_half_open_provider_is_not_left_reserved_after_earlier_success():
    now = [0.0]
    calls = []
    pool = ProviderPool(failure_threshold=1, cooldown_seconds=2, clock=lambda: now[0])

    def unhealthy(payload):
        calls.append("primary")
        raise TimeoutError("initial outage")

    def secondary(payload):
        calls.append("secondary")
        raise TimeoutError("secondary outage")

    pool.register("primary", unhealthy)
    pool.register("secondary", secondary)
    with pytest.raises(ProviderUnavailable):
        pool.invoke({})
    assert pool.status()["primary"]["circuit"] == "OPEN"
    assert pool.status()["secondary"]["circuit"] == "OPEN"

    # The primary recovers. Once cooldown expires it succeeds before the
    # secondary is reached; the secondary must not be reserved speculatively.
    pool.register("primary", lambda payload: calls.append("primary-recovered") or {"text": "ok"})
    now[0] += 3
    result = pool.invoke({})
    assert result["provider_id"] == "primary"
    assert pool.status()["secondary"]["circuit"] == "CLOSED"

    # Removing the recovered primary allows the secondary to be probed on a
    # later request; it must not be stuck behind a leaked HALF_OPEN flag.
    pool.unregister("primary")
    with pytest.raises(ProviderUnavailable):
        pool.invoke({})
    assert calls[-1] == "secondary"
    assert pool.status()["secondary"]["circuit"] == "OPEN"


 
def test_provider_response_size_limit_fails_closed_and_fails_over():
    pool = ProviderPool(failure_threshold=1, max_response_bytes=24)
    pool.register("oversized", lambda payload: {"text": "x" * 100})
    pool.register("fallback", lambda payload: {"text": "ok"})

    result = pool.invoke({})

    assert result["provider_id"] == "fallback"
    assert pool.status()["oversized"]["circuit"] == "OPEN"


@pytest.mark.parametrize("response", [
    {"score": float("nan")},
    {"payload": object()},
])
def test_non_finite_or_non_json_provider_responses_fail_closed(response):
    pool = ProviderPool(failure_threshold=1)
    pool.register("invalid", lambda payload: response)

    with pytest.raises(ProviderUnavailable, match="valid response"):
        pool.invoke({})

    assert pool.status()["invalid"]["circuit"] == "OPEN"


@pytest.mark.parametrize("limit", [0, -1, True, 1.5])
def test_invalid_provider_response_byte_limit_is_rejected(limit):
    with pytest.raises(ValueError, match="max_response_bytes"):
        ProviderPool(max_response_bytes=limit)


def test_status_reports_privacy_safe_latency_and_response_counts():
    now = [20.0]
    pool = ProviderPool(failure_threshold=2, clock=lambda: now[0])

    def slow_success(payload):
        now[0] += 0.25
        return {"text": "ok"}

    def failed(payload):
        now[0] += 0.5
        raise TimeoutError("do not expose this message")

    pool.register("primary", failed)
    pool.register("secondary", slow_success)
    result = pool.invoke({})
    assert result["provider_id"] == "secondary"
    status = pool.status()
    assert status["primary"]["request_attempts"] == 1
    assert status["primary"]["failed_responses"] == 1
    assert status["primary"]["successful_responses"] == 0
    assert status["primary"]["last_latency_seconds"] == 0.5
    assert status["primary"]["mean_latency_seconds"] == 0.5
    assert status["primary"]["last_error_type"] == "TimeoutError"
    assert "do not expose" not in str(status)
    assert status["secondary"]["request_attempts"] == 1
    assert status["secondary"]["successful_responses"] == 1
    assert status["secondary"]["failed_responses"] == 0
    assert status["secondary"]["last_latency_seconds"] == 0.25
    assert status["secondary"]["mean_latency_seconds"] == 0.25


def test_successful_recovery_resets_circuit_but_preserves_metrics():
    now = [0.0]
    pool = ProviderPool(failure_threshold=1, cooldown_seconds=2, clock=lambda: now[0])
    calls = []

    def recovering(payload):
        calls.append(1)
        if len(calls) == 1:
            raise TimeoutError()
        now[0] += 0.1
        return {"text": "recovered"}

    pool.register("primary", recovering)
    with pytest.raises(ProviderUnavailable):
        pool.invoke({})
    assert pool.status()["primary"]["failed_responses"] == 1
    now[0] += 3
    result = pool.invoke({})
    assert result["provider_id"] == "primary"
    status = pool.status()["primary"]
    assert status["circuit"] == "CLOSED"
    assert status["consecutive_failures"] == 0
    assert status["request_attempts"] == 2
    assert status["successful_responses"] == 1
    assert status["failed_responses"] == 1
    assert status["mean_latency_seconds"] == pytest.approx(0.05)

def test_request_payload_is_normalized_before_provider_invocation():
    pool = ProviderPool()
    observed = []

    source = UserDict(text="hello", nested={"value": 3})
    pool.register("provider", lambda payload: observed.append(payload) or {"text": "ok"})
    pool.invoke(source)
    source["text"] = "mutated after invocation"

    assert observed == [{"text": "hello", "nested": {"value": 3}}]
    assert type(observed[0]) is dict


@pytest.mark.parametrize("payload", [
    {"score": float("nan")},
    {"object": object()},
])
def test_non_json_or_non_finite_requests_fail_before_provider_call(payload):
    calls = []
    pool = ProviderPool()
    pool.register("provider", lambda value: calls.append(value) or {"text": "should not run"})

    with pytest.raises(ValueError, match="finite JSON"):
        pool.invoke(payload)

    assert calls == []
    assert pool.status()["provider"]["request_attempts"] == 0


def test_oversized_request_fails_before_provider_call():
    calls = []
    pool = ProviderPool(max_request_bytes=24)
    pool.register("provider", lambda payload: calls.append(payload) or {"text": "should not run"})

    with pytest.raises(ValueError, match="request exceeds"):
        pool.invoke({"prompt": "x" * 100})

    assert calls == []
    assert pool.status()["provider"]["request_attempts"] == 0


@pytest.mark.parametrize("limit", [0, -1, True, 1.5])
def test_invalid_provider_request_byte_limit_is_rejected(limit):
    with pytest.raises(ValueError, match="max_request_bytes"):
        ProviderPool(max_request_bytes=limit)

def test_provider_response_is_normalized_before_validation_and_return():
    pool = ProviderPool()
    observed = []

    class CustomMapping(dict):
        pass

    pool.register("provider", lambda payload: CustomMapping(text="ok", nested={"value": 2}))
    result = pool.invoke({}, validator=lambda value: observed.append(value) or type(value) is dict)

    assert type(result["result"]) is dict
    assert type(result["result"]["nested"]) is dict
    assert observed == [{"text": "ok", "nested": {"value": 2}}]



def test_failed_provider_cannot_mutate_payload_seen_by_fallback():
    received = []

    def mutating_primary(payload):
        payload["prompt"] = "tampered"
        payload["nested"]["items"].append("injected")
        raise TimeoutError("primary failed after mutation")

    def secondary(payload):
        received.append(payload)
        return {"text": "fallback"}

    pool = ProviderPool(failure_threshold=1)
    pool.register("primary", mutating_primary)
    pool.register("secondary", secondary)

    original = {"prompt": "original", "nested": {"items": ["safe"]}}
    result = pool.invoke(original)

    assert result["provider_id"] == "secondary"
    assert received == [{"prompt": "original", "nested": {"items": ["safe"]}}]
    # The caller's object is not modified by the provider pool either.
    assert original == {"prompt": "original", "nested": {"items": ["safe"]}}
