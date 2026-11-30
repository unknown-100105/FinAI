import os

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.rate_limit import (
    DEFAULT_REQUESTS_PER_MINUTE,
    LocalRateLimitMiddleware,
    SlidingWindowLimiter,
    configured_requests_per_minute,
)


def test_sliding_window_blocks_then_allows_after_expiry():
    limiter = SlidingWindowLimiter(limit=2, window_seconds=10)
    assert limiter.check("client-a", now=100).allowed
    assert limiter.check("client-a", now=101).allowed
    blocked = limiter.check("client-a", now=102)
    assert not blocked.allowed
    assert blocked.remaining == 0
    assert blocked.retry_after == 8
    assert limiter.check("client-a", now=110).allowed


def test_rate_limit_isolated_by_client_key():
    limiter = SlidingWindowLimiter(limit=1, window_seconds=30)
    assert limiter.check("client-a", now=1).allowed
    assert not limiter.check("client-a", now=2).allowed
    assert limiter.check("client-b", now=2).allowed


def test_bounded_client_cache_fails_closed_when_full():
    limiter = SlidingWindowLimiter(limit=3, window_seconds=30, max_clients=1)
    assert limiter.check("client-a", now=1).allowed
    denied = limiter.check("client-b", now=2)
    assert not denied.allowed
    assert denied.retry_after == 30
    # Once the existing client expires, a new key may be admitted.
    assert limiter.check("client-b", now=31).allowed


def test_zero_limit_disables_limiter():
    limiter = SlidingWindowLimiter(limit=0)
    assert limiter.check("client-a", now=1).allowed
    assert limiter.check("client-a", now=2).allowed


def test_env_setting_defaults_and_invalid_values(monkeypatch):
    monkeypatch.delenv("FINAI_RATE_LIMIT_PER_MINUTE", raising=False)
    assert configured_requests_per_minute() == DEFAULT_REQUESTS_PER_MINUTE
    monkeypatch.setenv("FINAI_RATE_LIMIT_PER_MINUTE", "25")
    assert configured_requests_per_minute() == 25
    monkeypatch.setenv("FINAI_RATE_LIMIT_PER_MINUTE", "0")
    assert configured_requests_per_minute() == 0
    monkeypatch.setenv("FINAI_RATE_LIMIT_PER_MINUTE", "-1")
    assert configured_requests_per_minute() == DEFAULT_REQUESTS_PER_MINUTE
    monkeypatch.setenv("FINAI_RATE_LIMIT_PER_MINUTE", "nope")
    assert configured_requests_per_minute() == DEFAULT_REQUESTS_PER_MINUTE


def test_middleware_limits_api_writes_but_not_health_gets():
    test_app = FastAPI()
    test_app.add_middleware(LocalRateLimitMiddleware, limit=2, window_seconds=60)

    @test_app.get("/health")
    def health():
        return {"status": "ok"}

    @test_app.post("/api/test")
    def api_write():
        return {"ok": True}

    @test_app.post("/outside")
    def non_api_write():
        return {"ok": True}

    client = TestClient(test_app)
    assert client.get("/health").status_code == 200
    first = client.post("/api/test")
    second = client.post("/api/test")
    third = client.post("/api/test")
    assert first.status_code == 200
    assert first.headers["RateLimit-Limit"] == "2"
    assert first.headers["RateLimit-Remaining"] == "1"
    assert second.status_code == 200
    assert third.status_code == 429
    assert third.json()["code"] == "RATE_LIMITED"
    assert third.headers["Retry-After"] == "60"
    assert client.post("/outside").status_code == 200
