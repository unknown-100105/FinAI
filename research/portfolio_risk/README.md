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


## Cyclic network feedback candidate (research-only)

Unlike the DAG propagation module above, this candidate permits directed cycles and solves an algebraic fixed point using synchronous iteration:


`shock(node) = clip(direct(node) + sum(previous-iteration upstream shock × edge weight), -100%, +100%)`


Module: `research/portfolio_risk/cyclic_propagation.py`. It requires every node's sum of incoming transmission coefficients to be at most 90%, a conservative contraction condition that guarantees convergence in the infinity norm under the bounded clipping rule. The solver stops when the maximum per-node change is at most the specified tolerance (default 1e-6 percentage points) or raises an explicit non-convergence error. The default limit is 500 iterations; maximum accepted iteration count is 1,000. It supports up to 100 nodes and 500 edges, validates IDs/coefficients/shocks, and returns per-node contributions and XAI assumptions.


Example: `research/portfolio_risk/examples/cyclic_propagation.json`. Run:


```bash
python -m research.portfolio_risk.cyclic_propagation --input research/portfolio_risk/examples/cyclic_propagation.json
python -m research.portfolio_risk.cyclic_propagation_benchmark --cases 200 --seed 20261201
```


A 200-case fixed-seed synthetic ablation (seed 20261201) ran with mean 10.98 nodes, 19.735 edges, and 9.365 iterations; mean direct-only loss 3.28997630%, mean cyclic-model loss 4.02849737%, mean difference +0.73852106 percentage points, and mean final delta 4.63864e-7. Observed mean runtime was 0.431654 ms in the local isolated test environment; runtime is machine-dependent. These figures are synthetic, model-conditional demonstrations—not empirical risk validation or evidence that feedback causes higher losses in real portfolios.


Decision: **DEFER production integration**. The cycle is instantaneous algebraic feedback, not temporal contagion. No graph discovery, calibration, uncertainty, covariance, liquidity, default, behavior, or real-data validation is included. Coefficients are assumed. The model is an experiment to test bounded cyclic propagation behavior only.


## Cyclic transmission-coefficient sensitivity sweep (research-only)

This experiment varies **all edge transmission coefficients together** while keeping node values and direct shocks fixed. It uses the cyclic solver at each scale and reports feasible scenario results, portfolio change ranges, and node shock envelopes. These ranges are scenario envelopes—not confidence intervals, probabilities, forecasts, or causal uncertainty estimates.

Run the example from the repository root:

```bash
python -m research.portfolio_risk.cyclic_sensitivity --input research/portfolio_risk/examples/cyclic_sensitivity.json --scales 0.5,0.75,1,1.25
python -m research.portfolio_risk.cyclic_sensitivity_benchmark --cases 200 --seed 20261201
```

The scale list must contain 2–9 unique positive values, include 1.0 as the reference, and not exceed 2.0. If a scaled graph violates the cyclic solver's 90% incoming-weight contraction condition, exceeds its coefficient bounds, or fails to converge, that scenario is returned as `INFEASIBLE` with a reason. The reference scale must be feasible; invalid baseline graphs raise an error. No coefficients are silently normalized.

The benchmark uses seeded synthetic graphs and reports feasibility rate and envelope widths to demonstrate solver sensitivity, not predictive accuracy. Keep this candidate isolated from production routing and portfolio decisions.
