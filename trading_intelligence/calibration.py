"""Probability forecast calibration diagnostics for historical binary outcomes.

No model is fitted here. Inputs must be out-of-sample forecasts aligned in time
with realized outcomes; the result is descriptive evidence, not a trading signal.
"""
from __future__ import annotations

from math import isfinite, log
from typing import Sequence


def _wilson_interval(successes: int, count: int, *, z: float = 1.959963984540054) -> tuple[float, float]:
    """Two-sided 95% Wilson score interval for a binomial frequency."""
    if count <= 0:
        raise ValueError("count must be positive")
    proportion = successes / count
    z2 = z * z
    denominator = 1.0 + z2 / count
    center = (proportion + z2 / (2.0 * count)) / denominator
    margin = z * ((proportion * (1.0 - proportion) / count + z2 / (4.0 * count * count)) ** 0.5) / denominator
    return max(0.0, center - margin), min(1.0, center + margin)


def evaluate_probability_calibration(
    predicted_probabilities: Sequence[float],
    outcomes: Sequence[int],
    *,
    bins: int = 10,
) -> dict:
    """Return Brier score, log loss, ECE and reliability bins.

    Equal-width bins are left-closed/right-open except the final bin, which
    includes 1.0. Empty bins are omitted from the returned reliability table.
    ECE is sample-weighted absolute calibration error, not a confidence bound.
    """
    if isinstance(bins, bool) or not isinstance(bins, int) or not 2 <= bins <= 20:
        raise ValueError("bins must be an integer in [2, 20]")
    if not isinstance(predicted_probabilities, Sequence) or isinstance(predicted_probabilities, (str, bytes)):
        raise ValueError("predicted_probabilities must be a sequence")
    if not isinstance(outcomes, Sequence) or isinstance(outcomes, (str, bytes)):
        raise ValueError("outcomes must be a sequence")
    if len(predicted_probabilities) != len(outcomes) or not 20 <= len(outcomes) <= 10000:
        raise ValueError("probability and outcome sequences must align and contain 20 to 10000 rows")

    probabilities: list[float] = []
    labels: list[int] = []
    for probability, outcome in zip(predicted_probabilities, outcomes):
        if isinstance(probability, bool):
            raise ValueError("probabilities must be numeric, not boolean")
        try:
            p = float(probability)
        except (TypeError, ValueError):
            raise ValueError("probabilities must be finite numbers") from None
        if not isfinite(p) or not 0.0 <= p <= 1.0:
            raise ValueError("probabilities must be finite and in [0, 1]")
        if type(outcome) is not int or outcome not in (0, 1):
            raise ValueError("outcomes must contain only integer 0 or 1 values")
        probabilities.append(p)
        labels.append(int(outcome))

    count = len(labels)
    prevalence = sum(labels) / count
    brier = sum((p - y) ** 2 for p, y in zip(probabilities, labels)) / count
    epsilon = 1e-15
    log_loss = -sum(
        y * log(max(p, epsilon)) + (1 - y) * log(max(1.0 - p, epsilon))
        for p, y in zip(probabilities, labels)
    ) / count
    base_brier = prevalence * (1.0 - prevalence)
    skill = None if base_brier == 0 else 1.0 - brier / base_brier

    groups = [{"count": 0, "probability_sum": 0.0, "outcome_sum": 0} for _ in range(bins)]
    for probability, outcome in zip(probabilities, labels):
        index = min(int(probability * bins), bins - 1)
        groups[index]["count"] += 1
        groups[index]["probability_sum"] += probability
        groups[index]["outcome_sum"] += outcome

    reliability = []
    weighted_error = 0.0
    for index, group in enumerate(groups):
        n = group["count"]
        if not n:
            continue
        mean_probability = group["probability_sum"] / n
        observed_frequency = group["outcome_sum"] / n
        error = abs(mean_probability - observed_frequency)
        weighted_error += n / count * error
        observed_ci_lower, observed_ci_upper = _wilson_interval(group["outcome_sum"], n)
        reliability.append({
            "bin": index,
            "lower_bound": index / bins,
            "upper_bound": (index + 1) / bins,
            "count": n,
            "mean_predicted_probability": mean_probability,
            "observed_frequency": observed_frequency,
            "observed_frequency_wilson_95_ci": {
                "lower": observed_ci_lower,
                "upper": observed_ci_upper,
            },
            "absolute_calibration_error": error,
        })

    return {
        "sample_count": count,
        "positive_rate": prevalence,
        "brier_score": brier,
        "log_loss": log_loss,
        "base_rate_brier_score": base_brier,
        "brier_skill_score_vs_base_rate": skill,
        "expected_calibration_error": weighted_error,
        "bin_count": bins,
        "reliability_bins": reliability,
        "method": "equal_width_bins_sample_weighted_ece",
    }
