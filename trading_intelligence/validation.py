"""Leakage-aware expanding-window splits for chronological model evaluation.

This module only defines data partitions. It does not fit models, select parameters,
or certify strategy performance. Callers must keep a final holdout untouched.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WalkForwardFold:
    """Half-open positional ranges; the embargo gap belongs to neither partition."""

    fold: int
    train_start: int
    train_end: int
    validation_start: int
    validation_end: int

    @property
    def train_indices(self) -> range:
        return range(self.train_start, self.train_end)

    @property
    def validation_indices(self) -> range:
        return range(self.validation_start, self.validation_end)


def expanding_window_folds(
    observation_count: int,
    *,
    folds: int = 3,
    min_train_size: int,
    validation_size: int | None = None,
    embargo: int = 0,
) -> tuple[WalkForwardFold, ...]:
    """Build chronological expanding-window folds without shuffling or overlap.

    Each validation block occurs strictly after its training block and embargo.
    When validation_size is omitted, the remaining observations are divided into
    equal-sized validation blocks. Any remainder is left unused at the end rather
    than silently changing fold sizes.
    """
    for name, value in (
        ("observation_count", observation_count),
        ("folds", folds),
        ("min_train_size", min_train_size),
        ("embargo", embargo),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an integer.")
    if validation_size is not None and (
        isinstance(validation_size, bool) or not isinstance(validation_size, int)
    ):
        raise ValueError("validation_size must be an integer when supplied.")
    if observation_count < 1 or folds < 1 or min_train_size < 1 or embargo < 0:
        raise ValueError("Counts must be positive and embargo cannot be negative.")

    available = observation_count - min_train_size - embargo * folds
    if validation_size is None:
        validation_size = available // folds
    if validation_size < 1:
        raise ValueError("Not enough observations for the requested folds.")
    required = min_train_size + folds * (embargo + validation_size)
    if required > observation_count:
        raise ValueError("Requested folds exceed the available observations.")

    result = []
    for index in range(folds):
        train_end = min_train_size + index * (validation_size + embargo)
        validation_start = train_end + embargo
        validation_end = validation_start + validation_size
        result.append(
            WalkForwardFold(
                fold=index + 1,
                train_start=0,
                train_end=train_end,
                validation_start=validation_start,
                validation_end=validation_end,
            )
        )
    return tuple(result)


def reserve_final_holdout(
    observation_count: int,
    *,
    holdout_size: int,
    minimum_research_size: int,
) -> tuple[range, range]:
    """Return chronological research and final-holdout ranges.

    The final holdout is a single contiguous suffix. It must not be used for
    feature selection, hyperparameter tuning, calibration, or repeated iteration.
    """
    for name, value in (
        ("observation_count", observation_count),
        ("holdout_size", holdout_size),
        ("minimum_research_size", minimum_research_size),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an integer.")
    if minimum_research_size < 1 or holdout_size < 1:
        raise ValueError("Research and holdout sizes must be positive.")
    if observation_count < minimum_research_size + holdout_size:
        raise ValueError("Not enough observations for the requested final holdout.")
    boundary = observation_count - holdout_size
    return range(0, boundary), range(boundary, observation_count)
