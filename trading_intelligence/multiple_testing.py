"""Small, dependency-free multiple-testing corrections for research screens."""
from __future__ import annotations

from math import isfinite
from typing import Sequence

_METHODS = {"BENJAMINI_HOCHBERG", "BENJAMINI_YEKUTIELI"}


def adjust_p_values(p_values: Sequence[float], method: str = "BENJAMINI_YEKUTIELI") -> list[float]:
    """Return monotone adjusted p-values in original order.

    Benjamini–Hochberg controls FDR under independence or suitable positive
    dependence. Benjamini–Yekutieli adds a harmonic factor and is conservative
    under arbitrary dependence. Neither fixes post-hoc universe selection.
    """
    if method not in _METHODS:
        raise ValueError("method must be BENJAMINI_HOCHBERG or BENJAMINI_YEKUTIELI.")
    values: list[float] = []
    for index, raw in enumerate(p_values):
        if isinstance(raw, bool):
            raise ValueError(f"p-value {index + 1} must be numeric, not boolean.")
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"p-value {index + 1} must be numeric.") from None
        if not isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError(f"p-value {index + 1} must be finite and between 0 and 1.")
        values.append(value)
    count = len(values)
    if count == 0:
        return []
    dependence_factor = 1.0
    if method == "BENJAMINI_YEKUTIELI":
        dependence_factor = sum(1.0 / rank for rank in range(1, count + 1))
    ordered = sorted(enumerate(values), key=lambda item: (item[1], item[0]))
    adjusted = [1.0] * count
    running_minimum = 1.0
    for rank in range(count, 0, -1):
        original_index, p_value = ordered[rank - 1]
        candidate = p_value * count * dependence_factor / rank
        running_minimum = min(running_minimum, candidate)
        adjusted[original_index] = min(1.0, running_minimum)
    return adjusted
