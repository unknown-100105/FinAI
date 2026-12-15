# Pairwise correlation gate in portfolio risk preview

## Purpose

The portfolio volatility preview already computes aggregate volatility from a caller-supplied covariance structure. This addition makes pairwise concentration visible in the same preview and allows an explicit maximum absolute-correlation threshold.

## API

`POST /api/v1/portfolio-risk/correlation-preview` accepts optional `max_absolute_correlation` in [0, 1]. When present, FinAI screens every pair in the submitted holdings-plus-candidate snapshot. Absolute correlation is used, so a strongly negative pair is not mistakenly treated as diversified for this simple concentration rule.

If any pair exceeds the threshold, the response reports `NO_TRADE`, reason `PAIRWISE_CORRELATION_LIMIT`, and the blocked pairs. A missing coefficient is not imputed as zero; the guard rejects incomplete matrices. Existing matrix validation (square, symmetric, finite, bounded, unit diagonal and positive semidefinite) remains in force.

## Safety boundary

This is a preview and decision-support gate, not an order authorization service. Inputs and timestamps are caller supplied; the response does not authenticate a market-data provider or prove that the covariance snapshot is point-in-time correct. It creates no orders and live execution remains disabled. Paper-order atomic enforcement, trusted feed provenance and venue-specific exposure semantics remain separate integration requirements.

## Test coverage

- Strong negative correlation breaches the absolute threshold.
- Missing pair coefficients fail closed with HTTP 422.
- Boolean threshold values are rejected rather than coerced to 1.
- Existing volatility, freshness and no-order response behavior remains covered by the portfolio-risk API suite.
