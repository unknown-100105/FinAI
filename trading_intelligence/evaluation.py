"""Chronological evaluation orchestration with a separate final holdout."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from math import isfinite
from statistics import fmean, pstdev
from typing import Any, TypeVar

from trading_intelligence.validation import expanding_window_folds, reserve_final_holdout

T = TypeVar("T")
MetricEvaluator = Callable[[Sequence[T], Sequence[T]], Mapping[str, float | int | None]]


def _validated_metrics(values: Mapping[str, float | int | None]) -> dict[str, float | None]:
    if not isinstance(values, Mapping) or not values:
        raise ValueError("Evaluator must return a non-empty metric mapping.")
    result: dict[str, float | None] = {}
    for name, value in values.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Metric names must be non-empty strings.")
        if value is None:
            result[name] = None
        elif isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"Metric {name!r} must be numeric or None.")
        else:
            numeric = float(value)
            if not isfinite(numeric):
                raise ValueError(f"Metric {name!r} must be finite.")
            result[name] = numeric
    return result


def evaluate_walk_forward(
    observations: Sequence[T],
    evaluator: MetricEvaluator[T],
    *,
    folds: int = 3,
    min_train_size: int,
    validation_size: int | None = None,
    embargo: int = 0,
) -> dict[str, Any]:
    """Fit/evaluate on each expanding fold; never touches a reserved holdout."""
    if not callable(evaluator):
        raise ValueError("evaluator must be callable.")
    partitions = expanding_window_folds(
        len(observations), folds=folds, min_train_size=min_train_size,
        validation_size=validation_size, embargo=embargo,
    )
    records: list[dict[str, Any]] = []
    metric_names: set[str] | None = None
    metric_values: dict[str, list[float]] = {}
    for fold in partitions:
        train = tuple(observations[fold.train_start:fold.train_end])
        validation = tuple(observations[fold.validation_start:fold.validation_end])
        metrics = _validated_metrics(evaluator(train, validation))
        names = set(metrics)
        if metric_names is None:
            metric_names = names
            metric_values = {name: [] for name in names}
        elif names != metric_names:
            raise ValueError("Evaluator metric names must be identical across folds.")
        for name, value in metrics.items():
            if value is not None:
                metric_values[name].append(value)
        records.append({
            "fold": fold.fold,
            "train_start": fold.train_start,
            "train_end": fold.train_end,
            "validation_start": fold.validation_start,
            "validation_end": fold.validation_end,
            "train_count": len(train),
            "validation_count": len(validation),
            "metrics": metrics,
        })
    summary = {
        name: {
            "mean": fmean(values) if values else None,
            "population_stddev": pstdev(values) if len(values) > 1 else (0.0 if values else None),
            "valid_fold_count": len(values),
        }
        for name, values in metric_values.items()
    }
    return {
        "status": "RESEARCH_ONLY",
        "folds": records,
        "summary": summary,
        "holdout_evaluated": False,
        "limitations": [
            "Fold metrics are caller-defined and are not pooled trade-level statistics.",
            "The caller must purge overlapping labels and choose an embargo suitable for its holding horizon.",
            "Parameter selection must use research folds only; do not tune against the final holdout.",
            "This harness does not authenticate data, model execution costs, or establish future trading edge.",
        ],
    }


def evaluate_final_holdout(
    observations: Sequence[T],
    evaluator: MetricEvaluator[T],
    *,
    holdout_size: int,
    minimum_research_size: int,
) -> dict[str, Any]:
    """Run one explicit final-suffix evaluation after choices are frozen."""
    if not callable(evaluator):
        raise ValueError("evaluator must be callable.")
    research_range, holdout_range = reserve_final_holdout(
        len(observations), holdout_size=holdout_size,
        minimum_research_size=minimum_research_size,
    )
    research = tuple(observations[research_range.start:research_range.stop])
    holdout = tuple(observations[holdout_range.start:holdout_range.stop])
    metrics = _validated_metrics(evaluator(research, holdout))
    return {
        "status": "HOLDOUT_EVALUATED_NOT_CERTIFIED",
        "research_count": len(research),
        "holdout_start": holdout_range.start,
        "holdout_end": holdout_range.stop,
        "holdout_count": len(holdout),
        "metrics": metrics,
        "limitations": [
            "The holdout is meaningful only if strategy and parameter choices were frozen beforehand.",
            "This function cannot detect repeated human inspection or hidden upstream leakage.",
            "Results remain conditional on supplied data, universe, costs, and evaluator assumptions.",
        ],
    }
