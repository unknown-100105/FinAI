# Reverse-stress research prototype

This research-only solver finds the market-wide percentage shock needed to reach a
specified portfolio loss, while holding optional sector, asset-class and holding
shocks constant. It is deliberately not wired into production API routes.

## Input format

Save the following as `reverse_stress.json`:

```json
{
  "scenario_name": "Target 25% drawdown",
  "target_loss_percent": 25,
  "market_shock_bounds": [-100, 100],
  "assets": [
    {"name": "Equity ETF", "quantity": 10, "current_price": 100, "sector": "Technology", "asset_class": "Equity"},
    {"name": "Debt Fund", "quantity": 5, "current_price": 200, "sector": "Fixed income", "asset_class": "Debt"}
  ],
  "sector_shocks": {"Technology": -5},
  "asset_class_shocks": {"Equity": -2},
  "holding_shocks": {}
}
```

Run from the repository root:

```bash
python scripts/run_reverse_stress.py --input reverse_stress.json
```

The solver validates holdings and shock categories through the existing forward
stress engine. It computes the target value from unshocked baseline value and
solves the continuous monotone value function by decimal bisection. The common
market shock is bounded by the configured interval (defaults to -100% to +100%).
Per-position total losses are floored at -100%; gains are not capped. When a
target cannot be attained within the bounds, the solver raises a clear error and
reports the attainable loss range.

## Correctness benchmark

```bash
python -m research.portfolio_risk.benchmark --cases 200 --seed 20261201
```

The deterministic synthetic benchmark constructs forward-stress scenarios, derives
their portfolio-loss targets, and checks that reverse solving recovers the
original market shock within 0.001 percentage points. It reports an ablation across
four fixed-shock configurations: market only, market+sector, market+asset-class,
and all layers (sector+asset-class+holding). It also reports solver wall-time
observations; these are CI environment timings, not portable latency guarantees.

CI runs unit tests and the fixed-seed 200-case ablation benchmark. A JSON fixture
is also executed through the CLI as an integration test.

## Method and limitations

- Loss target is relative to total unshocked market value.
- Sector, asset-class and holding shocks remain fixed during inversion.
- Shocks are additive, not compounded.
- The value function is monotone and continuous because per-position losses are
  floored at -100%.
- Inputs use current manually supplied quantities and prices.
- This is not a forecast, VaR, causal/systemic risk, investment advice, or
  probability estimate. No covariance, liquidity, volatility, taxes, slippage,
  defaults, time dynamics, feedback, or changing weights are modeled.
- Candidate is isolated under `research/portfolio_risk`; production behavior and
  existing portfolio APIs are unchanged pending review and broader benchmarks.


## Directed stress-propagation research prototype

A second isolated candidate propagates user-supplied direct shocks through a directed acyclic exposure graph. The graph is **assumed by the user**; this prototype does not discover causal edges or calibrate transmission values.


Input example: `research/portfolio_risk/examples/dag_propagation.json`

Run from the repository root:

```bash
python -m research.portfolio_risk.propagation --input research/portfolio_risk/examples/dag_propagation.json
```

Each node has an ID and baseline value. Each directed edge contains a transmission percentage (0–100). For each node in deterministic topological order, the final shock is the direct shock plus the sum of upstream final shocks multiplied by their edge transmission, clamped to -100%/+100%. Cycles, self-links, duplicate edges, unknown IDs, invalid percentages, and non-finite values are rejected. A trace lists every upstream contribution and clipping event. Nodes without incoming links receive only their direct shock.

The model is currency-agnostic and deterministic. It is not a causal model, a probability forecast, a calibrated systemic-risk estimate, or an investment recommendation. Coefficients and graph structure are unvalidated user assumptions. It omits feedback loops, covariance, time, liquidity, defaults, behavioral responses, uncertainty, and calibration. Keep it research-only until validation against a meaningful real-world or expert-curated benchmark.


### Reproducible direct-only vs propagation ablation

```bash
python -m research.portfolio_risk.propagation_benchmark --cases 200 --seed 20261201
```

The benchmark generates seeded synthetic DAGs and compares direct shocks with propagated shocks, reporting average direct and propagated loss, incremental loss, mean graph size, and observed runtime. These synthetic outcomes validate code behavior and illustrate the configured model only; they are not empirical risk performance.
