# Chronological evaluation contract

## Isolation between evaluator calls

The generic chronological evaluation harness passes deep-copied observation slices to every evaluator invocation. A callback can mutate its training or validation objects without changing the caller's original dataset or contaminating a later fold. The separately invoked final-holdout evaluator receives isolated research and holdout copies for the same reason.

This is defensive isolation, not a guarantee that upstream features are point-in-time correct. The evaluator remains responsible for fitting only on its training partition, avoiding external/global state, and not using validation or holdout data for parameter selection. A callback that deliberately reads an external copy of the full dataset can still leak information.

## Cost and compatibility

Deep copying adds memory and CPU overhead proportional to the objects passed to the evaluator. This is appropriate for the current bounded research harness, but callers should use compact immutable observations for large datasets. If observations contain non-copyable resources, convert them to plain records before evaluation; failures are not silently ignored.

## Status

The isolation regression is covered by `tests/test_chronological_evaluation.py`. It must be verified on the exact PR head by GitHub Actions before being marked verified. No claim is made here about OHLC order/position lifecycle integration, point-in-time universes, corporate actions, real-feed provenance, or strategy profitability.
