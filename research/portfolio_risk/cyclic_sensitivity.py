"""Global transmission-coefficient sensitivity sweep for cyclic stress research.

This experiment varies all user-supplied edge coefficients together. Results are
scenario envelopes, not probabilistic intervals, forecasts, or causal estimates.
"""
from __future__ import annotations

import argparse
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from .cyclic_propagation import run_cyclic_propagation

DEFAULT_SCALES = ("0.5", "0.75", "1", "1.25")
MAX_SCALES = 9
MAX_SCALE = Decimal("2")


def _scale(value: Any, index: int) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"scales[{index}] must be finite numeric input.")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError, OverflowError):
        raise ValueError(f"scales[{index}] must be finite numeric input.") from None
    if not number.is_finite() or number <= 0 or number > MAX_SCALE:
        raise ValueError(f"scales[{index}] must be greater than 0 and at most 2.")
    return number


def run_transmission_sensitivity(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    direct_shocks: dict[str, Any],
    scales: list[Any] | tuple[Any, ...] = DEFAULT_SCALES,
    scenario_name: str = "Cyclic transmission sensitivity",
    max_iterations: int = 500,
    tolerance_percent: Any = "0.000001",
) -> dict[str, Any]:
    """Compare feasible fixed-point results under global edge-weight scaling.

    Scale 1.0 is mandatory and serves as the reference. Scaled scenarios that
    violate the solver limits or fail to converge are reported as INFEASIBLE.
    No coefficients are silently normalized.
    """
    if not isinstance(scales, (list, tuple)) or not 2 <= len(scales) <= MAX_SCALES:
        raise ValueError(f"scales must contain between 2 and {MAX_SCALES} values.")
    parsed = [_scale(value, index) for index, value in enumerate(scales)]
    if len(set(parsed)) != len(parsed):
        raise ValueError("scales must be unique.")
    if Decimal("1") not in parsed:
        raise ValueError("scales must include 1.0 as the reference scenario.")
    if not isinstance(scenario_name, str) or not scenario_name.strip() or len(scenario_name.strip()) > 80:
        raise ValueError("scenario_name must be 1 to 80 characters.")
    parsed.sort()

    scenarios: list[dict[str, Any]] = []
    feasible: list[dict[str, Any]] = []
    reference: dict[str, Any] | None = None

    for scale in parsed:
        scaled_edges = []
        for edge in edges:
            scaled = dict(edge)
            try:
                coefficient = Decimal(str(edge["transmission_percent"])) * scale
            except (KeyError, InvalidOperation, ValueError, TypeError, OverflowError):
                raise ValueError("edges must contain valid transmission_percent values.") from None
            scaled["transmission_percent"] = str(coefficient)
            scaled_edges.append(scaled)
        try:
            analysis = run_cyclic_propagation(
                nodes=nodes,
                edges=scaled_edges,
                direct_shocks=direct_shocks,
                scenario_name=f"Transmission scale {scale}",
                max_iterations=max_iterations,
                tolerance_percent=tolerance_percent,
            )
        except ValueError as exc:
            if scale == Decimal("1"):
                raise
            scenarios.append({"scale": float(scale), "status": "INFEASIBLE", "reason": str(exc)})
            continue

        positions = [
            {
                "id": row["id"],
                "final_shock_percent": row["final_shock_percent"],
                "baseline_value": row["baseline_value"],
                "stressed_value": row["stressed_value"],
                "change": row["change"],
            }
            for row in analysis["positions"]
        ]
        result = {
            "scale": float(scale),
            "status": "CONVERGED",
            "iterations": analysis["iterations"],
            "final_max_delta_percent": analysis["final_max_delta_percent"],
            "net_change": analysis["net_change"],
            "net_change_percent": analysis["net_change_percent"],
            "gross_losses": analysis["gross_losses"],
            "gross_gains": analysis["gross_gains"],
            "stressed_total_value": analysis["stressed_total_value"],
            "positions": positions,
        }
        scenarios.append(result)
        feasible.append(result)
        if scale == Decimal("1"):
            reference = result

    if reference is None:  # Scale 1 is mandatory and must be feasible.
        raise ValueError("reference scenario at scale 1.0 was not feasible.")
    reference_positions = {row["id"].casefold(): row for row in reference["positions"]}
    position_maps = [{row["id"].casefold(): row for row in result["positions"]} for result in feasible]
    node_ranges = []
    for key, row in sorted(reference_positions.items()):
        values = [positions[key]["final_shock_percent"] for positions in position_maps]
        node_ranges.append({
            "id": row["id"],
            "min_shock_percent": min(values),
            "max_shock_percent": max(values),
            "feasible_scenario_count": len(values),
        })

    def value_range(field: str) -> dict[str, float]:
        values = [float(result[field]) for result in feasible]
        return {"min": min(values), "max": max(values)}

    return {
        "scenario_name": scenario_name.strip(),
        "method": "deterministic global transmission scaling; no probability weights",
        "reference_scale": 1.0,
        "scenario_count": len(scenarios),
        "feasible_count": len(feasible),
        "infeasible_count": len(scenarios) - len(feasible),
        "scenarios": scenarios,
        "reference": reference,
        "portfolio_ranges": {
            "net_change": value_range("net_change"),
            "net_change_percent": value_range("net_change_percent"),
            "gross_losses": value_range("gross_losses"),
            "gross_gains": value_range("gross_gains"),
            "stressed_total_value": value_range("stressed_total_value"),
        },
        "node_shock_ranges": node_ranges,
        "xai": {
            "assumptions": [
                "All edge coefficients are multiplied by a global scale; direct shocks and node values stay fixed.",
                "Scale 1.0 is the reference scenario.",
                "Infeasible scales are reported, not silently normalized or removed.",
            ],
            "limitations": [
                "Ranges are scenario envelopes, not confidence intervals, probability estimates, or forecasts.",
                "Transmission coefficients and graph structure are user assumptions, not calibrated.",
                "No time dynamics, causal discovery, defaults, liquidity, covariance, market impact, or behavior is modeled.",
                "Clipping can make the response nonlinear and change attribution.",
            ],
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a transmission sensitivity sweep on a cyclic stress graph.")
    parser.add_argument("--input", required=True, help="JSON scenario file")
    parser.add_argument("--scales", default=",".join(DEFAULT_SCALES), help="Comma-separated scales, must include 1.0")
    args = parser.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("input must be a JSON object.")
    scales = [item.strip() for item in args.scales.split(",") if item.strip()]
    result = run_transmission_sensitivity(
        nodes=payload.get("nodes"),
        edges=payload.get("edges"),
        direct_shocks=payload.get("direct_shocks", {}),
        scales=scales,
        scenario_name=payload.get("scenario_name", "Cyclic transmission sensitivity"),
        max_iterations=payload.get("max_iterations", 500),
        tolerance_percent=payload.get("tolerance_percent", "0.000001"),
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
