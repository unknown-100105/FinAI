## Provider resilience primitive — 2026-12-20

The dependency-free `llm/provider_resilience.py` module adds a server-side provider pool for deployments that inject configured adapters. It supports ordered failover, per-provider circuit breakers, bounded retry attempts, explicit retry-safety opt-in, response validation and non-secret health status.

| Requirement | Implementation | Boundary |
|---|---|---|
| Multiple endpoints | Register ordered adapter callables | No provider is bundled or configured by default |
| Circuit behavior | Consecutive failures open a circuit for a bounded cooldown | Failure tracking, not an active network health probe |
| Retry | Bounded retry for caller-marked retry-safe requests | No automatic sleep/backoff; transport adapters own timeout/backoff and quota semantics |
| Validation | Mapping response + optional caller validator; error envelopes rejected | Task-specific schema validation remains caller responsibility |
| Concurrency | A re-entrant lock protects registry and circuit-state mutations; adapter calls run outside the lock | In-flight calls use a registration snapshot; unregister does not cancel an active request |
| Security | No credentials stored; exception messages are not returned in status | Caller must minimize payload and keep secrets server-side |
| Graceful degradation | Tries next configured provider; reports fallback provider and degraded flag | No configured provider yields explicit unavailable, never synthetic output |

The concurrency contract is deliberate: a slow adapter cannot hold the registry lock, status reads remain available, and a concurrent unregister cannot invalidate the circuit object held by an in-flight invocation. A successful in-flight call does not recreate a provider that was unregistered while it ran.

The primitive is not wired to a hosted endpoint: the project has no platform-operated inference capacity or authorized provider credentials. It is exercised with deterministic fixtures only. It does not create a free hosted inference service. The ₹0 application path remains deterministic, fixture-backed and usable without this pool.

Tests in `tests/test_provider_resilience.py` cover fallback, circuit cooldown, retry opt-in, malformed responses, empty configuration, unregister during an in-flight request, and concurrent registry/status operations. Exact-head CI is required before calling the tranche verified.

### Retry/circuit interaction regression — 2026-12-20

A retry-safe request now stops retrying the current provider immediately when a failed attempt crosses the circuit-breaker threshold. It then proceeds to the next configured provider. This prevents a retry loop from continuing to call an endpoint after the same invocation has opened its circuit. A regression verifies that a four-attempt retry budget produces exactly one primary call followed by secondary failover when the threshold is one. Retry-safe remains an explicit caller assertion; transport timeouts, exponential backoff, quotas and provider health probes remain adapter responsibilities.


### Half-open probe concurrency — 2026-12-20

After a provider cooldown expires, the pool now reserves a single half-open probe under the registry lock. Concurrent invocations skip that provider while its recovery probe is in flight and continue to later providers. A successful probe closes and resets the circuit; a failed probe clears the reservation and reopens the circuit for another cooldown. Status reports `HALF_OPEN` while the probe is active.

This prevents a recovery burst from sending multiple simultaneous requests to a provider that has just recovered or is still unhealthy. It does not provide distributed coordination across multiple application processes; each process has its own in-memory circuit state. The regression blocks one recovery probe and verifies a concurrent request fails over without invoking the primary again.

The recovery regression also covers a failed half-open probe: the reservation is released, the circuit reopens for a new cooldown, and the same invocation fails over to the secondary provider. This behavior remains process-local.

### Lazy half-open reservation — 2026-12-20

The pool no longer reserves half-open probes while constructing the provider snapshot. A provider is claimed only when invocation reaches it, and the circuit state is rechecked under the lock immediately before the adapter call. This avoids a subtle lockout: if an earlier provider succeeds and returns, a later recovered provider must not be left permanently marked HALF_OPEN without ever receiving a probe. The new regression opens two circuits, recovers the first provider, confirms early success leaves the second unreserved, then removes the first and proves the second can be probed on a subsequent call.

The reservation remains single-probe and process-local. Adapter transport timeout/backoff, distributed coordination, active health checks, quotas and real hosted inference remain outside this dependency-free primitive.

 
### Bounded, JSON-safe provider responses — 2026-12-20

The pool now enforces a configurable positive max_response_bytes limit (default 1 MiB) and requires provider results to serialize as finite JSON before task validation. Oversized, non-JSON and non-finite responses are treated as provider failures and follow the same circuit/failover path; no truncated or partially parsed output is returned. This is a defensive in-process response bound, not a substitute for transport-level streaming limits, request timeouts, schema validation or upstream quota enforcement. Tests cover oversized output with secondary failover, NaN/custom-object rejection and invalid byte-limit configuration.


### Privacy-safe provider telemetry — 2026-12-20

Provider status now reports per-process attempt count, successful/failed response counts, last adapter-call latency and arithmetic mean adapter-call latency. Metrics are updated for failed validation/transport attempts as well as successful responses, and remain available across a successful circuit recovery. Status continues to expose only the exception class, never exception text or payload content.

Latency measures the synchronous adapter invocation plus in-process response validation/serialization; it is not end-to-end network latency unless the adapter's invocation includes the complete transport lifecycle. It is process-local, resets on process restart/unregister, and is not a durable monitoring or billing/quota system. No throughput or resource benchmark is claimed.

### Bounded, normalized request payloads — 2026-12-20

The provider pool now JSON-normalizes each request before the first adapter is invoked. Requests must serialize as finite JSON objects and remain within a configurable `max_request_bytes` ceiling (default 1 MiB). The normalized snapshot—not the caller's original Mapping object—is passed consistently to every failover endpoint. Non-JSON values, NaN/Infinity, and oversized requests fail before any provider call and do not increment provider-attempt telemetry or trip a provider circuit.

This is an in-process request-boundary guard, not a secret scanner, authorization layer, transport streaming cap, prompt-injection defense or network timeout. Callers must still exclude credentials and unnecessary personal/portfolio data, enforce task-specific schemas and configure server-side authentication/quotas. Tests cover custom Mapping normalization, non-JSON/non-finite rejection, byte-limit rejection and invalid limit configuration.

### Normalized provider response contract — 2026-12-20

After finite-JSON serialization and the response-byte check, the provider response is now decoded into a plain JSON object before task validation and return. Validators therefore see the same normalized representation that callers receive; custom Mapping subclasses and nested objects cannot leak through as non-JSON runtime types. Non-object JSON responses fail closed. This complements the request normalization and keeps both sides of the adapter boundary JSON-shaped.


### Isolated request snapshots across failover — 2026-12-20

Every adapter attempt now receives a fresh JSON-decoded copy of the already validated and size-bounded request snapshot. A provider that mutates its input before timing out or returning an invalid response cannot alter the request subsequently delivered to a fallback provider. The caller's original mapping is also left untouched. A regression mutates both top-level and nested fields in the primary adapter, then verifies the secondary receives the original values.

This is defensive isolation between in-process adapters; it is not a sandbox against arbitrary adapter code, and it does not replace process isolation, authentication, secret minimization or transport controls.


### AMIO remote-data consent gate — 2026-12-27

AMIO now exposes `remote_data_consent_required` in route decisions and requires
`remote_data_consent=True` on each call to `AMIO.invoke` that selects the hosted
multilingual LLM engine. The check requires the literal boolean `True`; omitted,
false and merely truthy values are rejected with `PermissionError` before the
provider pool is invoked. Successful invocation results identify consent as
granted for that invocation only.

This is an enforcement boundary in the AMIO Python API, not a complete consent
workflow or persisted user preference. A calling application must still show
the user the provider identity and the exact categories of data to be transferred
before calling AMIO, obtain the user's choice, minimize the payload, and exclude
credentials/secrets. Consent is not reusable for later requests. Deterministic
risk/finance tasks remain ineligible for hosted invocation.

Regression coverage verifies that missing, false and non-boolean truthy consent
never call an injected provider; the authorized explanation path succeeds.
This does not establish that an application-wide provider pool is configured
or that hosted inference is integrated into the production request path.
