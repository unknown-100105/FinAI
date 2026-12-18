# Minimum Sufficient Intelligence (MSI) routing experiment

An isolated, deterministic route planner that chooses the lowest estimated-cost
capability-sufficient pathway. It does not execute a model, retrieval adapter,
tool, trade, or other action.

## Capability routes

| Path | Capabilities | Cost units | Estimated latency |
|---|---|---:|---:|
| deterministic_math | calculation, validation | 0 | 1 ms |
| lexical_search | retrieval, evidence | 0 | 5 ms |
| hybrid_search | retrieval, evidence, semantic | 1 | 25 ms |
| statistical_analysis | statistics, calculation | 1 | 10 ms |
| causal_simulation | causal, simulation, calculation | 2 | 50 ms |
| local_generation | generation, synthesis, multilingual | 3 | 250 ms |
| local_retrieval_synthesis | retrieval, evidence, generation, synthesis | 4 | 350 ms |
| local_hybrid_synthesis | retrieval, evidence, semantic, generation, synthesis | 5 | 450 ms |
| local_causal_synthesis | causal, simulation, generation, synthesis | 5 | 600 ms |
| cloud routes | provider-dependent capability subsets | 6–7 | 500–900 ms |

Costs and latency values are **illustrative planning units, not measured FinAI
runtime metrics**. They must be calibrated using actual benchmark runs before
making performance claims.

## Behavior

- Selects only routes that satisfy all required capabilities.
- Local routes are preferred by default; cloud is opt-in.
- Optional cost/latency caps filter candidate routes.
- Selection uses deterministic cost, latency, and route-ID tie-breaks.
- Plans include verification steps for evidence, generated content, causal
  scenarios, and safety-sensitive tasks.
- Unsupported capabilities fail closed with `RouteUnavailable`.

## Example

```python
from research.msi import TaskProfile, select_route

plan = select_route(TaskProfile(frozenset({"retrieval", "evidence", "semantic"})))
assert plan.route_id == "hybrid_search"
```

## Limitations

This is a planner-only research candidate, not a production router or benchmark.
It does not check the actual readiness, accuracy, resource usage, availability,
or provider cost of a route, and it does not enforce human review. The production
FinAI router remains unchanged. Before integration, compare routes on a frozen
query set and measure task quality, coverage, safe rejection, latency, memory,
and cost; use ablations to test whether the route-selection criteria help.
