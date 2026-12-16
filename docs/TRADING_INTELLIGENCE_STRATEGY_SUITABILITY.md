# Strategy suitability ranking (research/scanner layer)

**Status:** implemented as an isolated deterministic Python module; unit regressions added. It is not yet mounted as an API endpoint or UI workspace.

`trading_intelligence/strategy_suitability.py` exposes `rank_strategy_candidates(context, candidates)`. It provides a small, inspectable ranking layer above signal generation and below independent risk enforcement.

## Contract and abstention

The caller must provide asset class, regime, data status, observation age and maximum permitted age. Candidates must provide strategy style, gross expected edge, estimated costs, confidence, liquidity score and an explicit risk approval. The function:

- Rejects unsupported asset classes and unknown regimes; requires a VALID data status and bounded, finite freshness metadata.
- Computes net edge after supplied costs and requires it to exceed the configured floor.
- Uses a transparent heuristic suitability score (regime/style fit, supplied confidence, supplied liquidity, and a bounded net-edge contribution). This score is **not** a calibrated probability, expected return or recommendation.
- Returns `NO_TRADE` if global context gates fail or no candidate clears its own risk, net-edge and score gates.
- Labels scalping as `RESEARCH_SIMULATION_ONLY`; it can never be promoted to an executable recommendation by this module.
- Returns reason codes and stable candidate indices so callers can audit why a candidate abstained.

The module does not fetch quotes, infer news sentiment, estimate correlations, authenticate provider data, calculate contract margin, or authorize orders. Caller-supplied `risk_approved` is a gate assertion, not a substitute for the paper ledger's transaction-time controls. The output status `SUITABLE_FOR_REVIEW` means only that this narrow screen passed.

## Supported initial strategy styles

Trend following, momentum, mean reversion, breakout, pairs, market-neutral, hedging and research-only scalping. Unknown styles are omitted rather than silently mapped to a nearby style. Asset-class allow-list currently covers equity, ETF, index, commodity, FX and crypto; options/futures remain blocked from this generic screen until their contract, expiry, settlement, multiplier, margin and cost models are explicitly supplied by a specialized path.

## Regression coverage

`tests/test_strategy_suitability.py` covers a positive review candidate, stale/missing data, unknown regime/asset, edge consumed by costs, risk denial, scalping restriction, unknown styles, non-finite/boolean inputs and score-floor abstention. The repository's broad Python regression should discover this test file. No local test execution is claimed by the GitHub connector. Check exact-head Actions before treating the commit as CI-verified.

## Next integration boundary

Before API/UI integration, add strict request/response schemas and mount this function behind the existing capability/feature-flag pattern. Wire only server-observed market timestamps and data provenance; never let browser-supplied freshness assert trust. Keep final paper BUY risk enforcement in the ledger transaction. Do not connect this screen to live brokerage execution.


## Portfolio circuit-breaker inputs (Dec 17, 2026)

The shared suitability gate now accepts an explicit boolean kill-switch state and
caller-supplied current/max drawdown percentages. An active switch or drawdown
strictly above the configured limit adds a reason and forces `NO_TRADE`, even
when the candidate's modeled net edge is positive. Equality with the drawdown
limit is not treated as exceeded by this helper; systems requiring pre-emptive
shutdown at equality should configure the limit or apply a stricter upstream
policy. Numeric values must be finite and non-negative. The kill-switch flag is
strictly boolean (integers such as 1 are rejected).

These are explicit inputs, not a persistent global switch or a trusted portfolio
measurement. Callers must derive drawdown from their authoritative account/equity
ledger and provide the actual switch state. The helper does not independently
read holdings, compute peak-to-trough equity drawdown, persist a switch, reserve
risk atomically, or authorize orders. It remains a research/paper suitability
screen; live brokerage remains disabled.
