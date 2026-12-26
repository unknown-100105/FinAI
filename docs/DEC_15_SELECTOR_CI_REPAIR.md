# Dec 15 — volatility selector CI expectation repair

## Finding

The exact PR head `27eed24079cee8004bbf597a5413f31aab776736` failed Core Validation and Full Python Regression because one existing selector test still expected the retired engine identifier `realized_log_return_volatility_baseline`.

The current `llm/task_model_selector.py` deliberately recommends `sample_and_ewma_realized_volatility_estimators`, whose documented behavior is descriptive sample volatility plus an optional fixed-decay EWMA estimate. The stale test expectation did not match the current selector contract. The failing test was `tests/test_task_model_selector.py::test_volatility_selects_descriptive_statistical_baseline_without_provider`.

## Repair

- Updated only the expected selected-engine identifier in the regression test.
- Kept the model family, keyless/no-provider behavior and `NOT_MEASURED` benchmark assertion.
- No production model-selection logic or risk policy was changed.

## Exact-head CI evidence before repair

On `27eed24079cee8004bbf597a5413f31aab776736`:
- Push Core Validation #2676 failed in backend-keyless; frontend build, Windows launcher parse and RAG keyless jobs passed.
- Push Full Python Regression #2513 failed: 1,629 passed, 1 failed.
- PR Core Validation #2677 and PR Full Python Regression #2514 failed for the same stale expectation.
- Knowledge Substrate, Research Schema, Concept Bottleneck and Agent Skills workflows passed.

The failure logs identify exactly one assertion mismatch; the production selector currently returns the newer engine name. The repair commit must receive fresh exact-head CI before it is called verified.

## Limits

This repairs a test contract only. It does not add a volatility forecast, prove statistical calibration, or provide a market signal. The selector's own benchmark evidence remains `NOT_MEASURED`. No local test execution or Windows runtime test is claimed.
