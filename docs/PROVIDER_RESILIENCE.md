## Provider resilience primitive — 2026-12-20

The new llm/provider_resilience.py module adds a dependency-free server-side provider pool for deployments that inject configured adapters. It supports ordered failover, per-provider circuit breakers, bounded retry attempts, explicit retry-safety opt-in, response validation and non-secret health status.

| Requirement | Implementation | Boundary |
|---|---|---|
| Multiple endpoints | Register ordered adapter callables | No provider is bundled or configured by default |
| Circuit behavior | Consecutive failures open a circuit for a bounded cooldown | Failure tracking, not an active network health probe |
| Retry | Bounded retry for caller-marked retry-safe requests | No automatic sleep/backoff; transport adapters own timeout/backoff and quota semantics |
| Validation | Mapping response + optional caller validator; error envelopes rejected | Task-specific schema validation remains caller responsibility |
| Security | No credentials stored; no exception message returned in status | Caller must minimize payload and keep secrets server-side |
| Graceful degradation | Tries next configured provider; reports fallback provider and degraded flag | No configured provider yields explicit unavailable, never synthetic output |

The primitive is not yet wired to a hosted endpoint: the project has no platform-operated inference capacity or authorized provider credentials. It is exercised with deterministic fixtures only. It does not create a free hosted inference service. The ₹0 application path remains deterministic, fixture-backed and usable without this pool.

Tests in tests/test_provider_resilience.py cover fallback, circuit cooldown, retry opt-in, malformed responses and empty configuration. Exact-head CI is required before calling the tranche verified.
