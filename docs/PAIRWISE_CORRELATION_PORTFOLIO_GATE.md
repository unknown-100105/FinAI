# Pairwise correlation gate in portfolio risk preview

## Purpose

The portfolio volatility preview already computes aggregate volatility from a caller-supplied covariance structure. This addition makes pairwise concentration visible in the same preview and allows an explicit maximum absolute-correlation threshold.

## API

`POST /api/v1/portfolio-risk/correlation-preview` accepts optional `max_absolute_correlation` in [0, 1]. When present, FinAI screens every pair in the submitted holdings-plus-candidate snapshot. Absolute correlation is used, so a strongly negative pair is not mistakenly treated as diversified for this simple concentration rule.

If any pair exceeds the threshold, the response reports `NO_TRADE`, reason `PAIRWISE_CORRELATION_LIMIT`, and the blocked pairs. A missing coefficient is not imputed as zero; the guard rejects incomplete matrices. The correlation snapshot has its own `correlation_observed_at` timestamp and `max_correlation_age_seconds` (default 300 seconds, bounded to 24 hours). This timestamp is deliberately separate from the candidate quote's `observed_at`: a fresh quote cannot make an old correlation estimate fresh. Missing or stale correlation timestamps add `CORRELATION_FRESHNESS_UNVERIFIED` or `CORRELATION_ESTIMATES_STALE` to `no_trade_reasons`. Existing matrix validation (square, symmetric, finite, bounded, unit diagonal and positive semidefinite) remains in force.

## Safety boundary

This is a preview and decision-support gate, not an order authorization service. Inputs and timestamps are caller supplied; the response does not authenticate a market-data provider or prove that the covariance snapshot is point-in-time correct. It creates no orders and live execution remains disabled. Paper-order atomic enforcement, trusted feed provenance and venue-specific exposure semantics remain separate integration requirements.

## Test coverage

- Strong negative correlation breaches the absolute threshold.
- Pairwise screening abstains when its own timestamp is missing or stale, even if the candidate quote timestamp is recent.
- Fresh candidate timestamps do not refresh a stale correlation snapshot.
- Missing pair coefficients fail closed with HTTP 422.
- Boolean threshold values are rejected rather than coerced to 1.
- Existing volatility, freshness and no-order response behavior remains covered by the portfolio-risk API suite.
