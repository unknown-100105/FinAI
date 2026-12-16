# Historical probability calibration diagnostics

FinAI now exposes `POST /api/v1/trading-intelligence/calibration/evaluate` for
evaluating probability forecasts against realized binary outcomes.

## Contract

- Supply 20–10,000 aligned rows of probabilities in [0, 1] and outcomes 0/1.
- The endpoint returns Brier score, log loss, Brier skill versus a constant
  prevalence baseline, equal-width reliability bins and sample-weighted ECE.
- Exact 0/1 probabilities are clipped only for finite log-loss calculation;
  Brier score and calibration bins use the original values.
- Empty bins are omitted. The final bin includes probability 1.0.
- Boolean values, non-finite values, invalid labels and mismatched lengths fail.

## Interpretation and safety

This is a descriptive diagnostic, not a probability model, calibration
transform, signal generator or proof of trading edge. Inputs must be genuinely
out-of-sample and chronologically aligned; the API cannot verify that property.
ECE depends on bin count and sample size. Each non-empty reliability bin also
reports a two-sided 95% Wilson score interval for its observed frequency; these
intervals quantify binomial sampling uncertainty only and do not correct serial
dependence, regime shifts, repeated model selection, overlapping labels or
multiple testing. A low Brier score can reflect a low base rate, so compare the
returned base-rate Brier and skill score. A one-class sample has undefined skill
and returns null rather than NaN.

No market feed, model provider, broker, paid service or local model is required.
The endpoint returns historical diagnostics only and never authorizes an order.

## Sampling uncertainty

Each non-empty reliability bin also reports a two-sided 95% Wilson score
interval for its observed outcome frequency. This avoids presenting a small
bin's empirical hit rate as if it were known precisely; intervals remain wide
when sample counts are low. The interval is descriptive binomial uncertainty,
not a correction for serial dependence, regime shifts, repeated model
selection, overlapping labels or multiple testing. Use independent,
chronologically held-out observations and treat the bins as diagnostics, not
trade authorization.


## Portfolio pairwise-correlation gate

The reusable deterministic portfolio-volatility evaluator also accepts an optional `max_absolute_correlation` threshold. When enabled, any off-diagonal pair whose absolute correlation is strictly greater than the threshold is reported in `blocked_correlation_pairs`. For a proposed candidate, only pairs involving that candidate trigger the pairwise abstention; existing-book pairs remain separately visible as existing portfolio diagnostics. Both positive and negative high-magnitude correlations are screened. Equality to the threshold is allowed. The threshold is disabled when omitted for backward compatibility. This is a caller-supplied matrix diagnostic, not an estimate, authenticated feed, or atomic paper-order control.


## API integration verification

The keyless FastAPI contract is exercised in
`tests/test_strategy_suitability_api.py`: a balanced 20-row fixture verifies
that the endpoint returns diagnostics with explicit historical-only and
broker-disabled flags; malformed length, boolean probability and non-binary
outcome payloads must return HTTP 422. This test uses synthetic fixtures and
does not validate the caller's out-of-sample chronology or a live forecast
source.
