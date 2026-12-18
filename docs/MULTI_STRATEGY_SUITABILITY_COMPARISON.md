# Multi-strategy suitability comparison

## Delivered on 013d75a

Added `POST /api/v1/trading-intelligence/suitability/compare` as a deterministic candidate-ranking layer over the shared fail-closed suitability gate.

- Accepts 1–20 candidate strategies, each with edge/cost, timestamp, risk budget, metadata and optional event-context requirements.
- Evaluates all candidates against one server UTC evaluation instant.
- Rejects duplicate strategy identifiers case-insensitively.
- Ranks only candidates that pass every gate by net edge after caller-declared costs; deterministic identifier ordering breaks ties.
- Returns failed candidates separately with their explicit abstention reasons.
- Returns top-level `NO_TRADE` when no candidate qualifies.
- Explicitly marks the result research-only, with live market data and brokerage execution disabled.

## Safety and evidence boundary

This endpoint does not estimate expected returns, calibrate confidence, authenticate timestamps or market feeds, discover event/news facts, or reserve risk atomically with a paper order. Its inputs remain caller-supplied research estimates. A ranked candidate is not an order instruction. No live orders, paid resources, hosted inference or credentials are involved.

## Regression coverage

Added API tests for ranked eligible candidates, event-context abstention, all-candidates-fail `NO_TRADE`, and case-insensitive duplicate IDs. Exact-head CI must pass before this change is called verified; no local execution or Windows runtime verification is claimed.
