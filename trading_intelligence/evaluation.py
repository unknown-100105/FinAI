"""Chronological evaluation orchestration with a separate final holdout."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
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
    purge_bars: int = 0,
) -> dict[str, Any]:
    """Evaluate expanding folds with an explicit label-overlap purge.

    ``purge_bars`` is the number of observations at the end of each training
    window excluded to prevent forward-label horizons from overlapping the
    following validation window. It is added conservatively to ``embargo``.
    """
    if not callable(evaluator):
        raise ValueError("evaluator must be callable.")
    if isinstance(purge_bars, bool) or not isinstance(purge_bars, int) or purge_bars < 0:
        raise ValueError("purge_bars must be a non-negative integer.")
    if isinstance(embargo, bool) or not isinstance(embargo, int) or embargo < 0:
        raise ValueError("embargo must be a non-negative integer.")
    effective_gap = embargo + purge_bars
    partitions = expanding_window_folds(
        len(observations), folds=folds, min_train_size=min_train_size,
        validation_size=validation_size, embargo=effective_gap,
    )
    records: list[dict[str, Any]] = []
    metric_names: set[str] | None = None
    metric_values: dict[str, list[float]] = {}
    for fold in partitions:
        train = tuple(deepcopy(observations[fold.train_start:fold.train_end]))
        validation = tuple(deepcopy(observations[fold.validation_start:fold.validation_end]))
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
            "excluded_range": [fold.train_end, fold.validation_start],
            "embargo_bars": embargo,
            "purge_bars": purge_bars,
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
        "purge_bars": purge_bars,
        "embargo_bars": embargo,
        "effective_gap_bars": effective_gap,
        "limitations": [
            "Fold metrics are caller-defined and are not pooled trade-level statistics.",
            f"Label purge: {purge_bars} bars; embargo: {embargo} bars; combined excluded gap: {effective_gap} bars.",
            "Set purge_bars at least as large as the forward-label horizon; the caller remains responsible for label semantics.",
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
    purge_bars: int = 0,
) -> dict[str, Any]:
    """Evaluate a final suffix after removing research labels that overlap it."""
    if not callable(evaluator):
        raise ValueError("evaluator must be callable.")
    if isinstance(purge_bars, bool) or not isinstance(purge_bars, int) or purge_bars < 0:
        raise ValueError("purge_bars must be a non-negative integer.")
    research_range, holdout_range = reserve_final_holdout(
        len(observations), holdout_size=holdout_size,
        minimum_research_size=minimum_research_size + purge_bars,
    )
    effective_research_end = research_range.stop - purge_bars
    research = tuple(deepcopy(observations[research_range.start:effective_research_end]))
    holdout = tuple(deepcopy(observations[holdout_range.start:holdout_range.stop]))
    metrics = _validated_metrics(evaluator(research, holdout))
    return {
        "status": "HOLDOUT_EVALUATED_NOT_CERTIFIED",
        "research_count": len(research),
        "purge_bars": purge_bars,
        "purged_range": [effective_research_end, research_range.stop],
        "holdout_start": holdout_range.start,
        "holdout_end": holdout_range.stop,
        "holdout_count": len(holdout),
        "metrics": metrics,
        "limitations": [
            "The holdout is meaningful only if strategy and parameter choices were frozen beforehand.",
            "The trailing research purge removes labels that would overlap the holdout only when purge_bars matches the supplied forward-label horizon.",
            "This function cannot detect repeated human inspection or hidden upstream leakage.",
            "Results remain conditional on supplied data, universe, costs, and evaluator assumptions.",
        ],
    }
