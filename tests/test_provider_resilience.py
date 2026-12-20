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
    try:
        pool.invoke({})
    except ProviderUnavailable:
        pass
    assert len(attempts) == 1
    assert pool.invoke({}, retry_safe=True)["provider_id"] == "p"
    assert len(attempts) == 3


def test_invalid_responses_fail_closed_and_no_provider_is_explicit():
    try:
        ProviderPool().invoke({})
        assert False, "expected unavailable"
    except ProviderUnavailable as exc:
        assert "No inference providers" in str(exc)
    pool = ProviderPool(failure_threshold=1)
    pool.register("bad", lambda payload: {"text": ""})
    try:
        pool.invoke({}, validator=lambda result: bool(result.get("text")))
        assert False, "expected invalid response"
    except ProviderUnavailable as exc:
        assert "valid response" in str(exc)
