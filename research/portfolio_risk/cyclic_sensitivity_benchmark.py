"""Seeded benchmark for cyclic stress transmission-scale sensitivity."""
from __future__ import annotations

import argparse
import json
import random
from statistics import mean
from typing import Any

from .cyclic_sensitivity import run_transmission_sensitivity


def run_benchmark(cases: int = 200, seed: int = 20261201) -> dict[str, Any]:
    if isinstance(cases, bool) or not isinstance(cases, int) or not 1 <= cases <= 5000:
        raise ValueError("cases must be an integer between 1 and 5000.")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer.")
    rng = random.Random(seed)
    feasible_rates: list[float] = []
    portfolio_widths: list[float] = []
    node_widths: list[float] = []
    reference_losses: list[float] = []
    for _ in range(cases):
        count = rng.randint(6, 14)
        nodes = [{"id": f"N{index:02d}", "value": rng.randint(100, 20000)} for index in range(count)]
        edges: list[dict[str, Any]] = []
        inbound = [0] * count
        for target in range(count):
            source = (target - 1) % count
            weight = rng.randint(5, 12)
            edges.append({"source": f"N{source:02d}", "target": f"N{target:02d}", "transmission_percent": weight, "relation": "ring"})
            inbound[target] += weight
        for target in range(count):
            for _ in range(rng.randint(0, 2)):
                source = rng.randrange(count)
                if source == target or any(e["source"] == f"N{source:02d}" and e["target"] == f"N{target:02d}" for e in edges):
                    continue
                weight = rng.randint(1, 5)
                if inbound[target] + weight <= 55:
                    edges.append({"source": f"N{source:02d}", "target": f"N{target:02d}", "transmission_percent": weight, "relation": "secondary"})
                    inbound[target] += weight
        shocks: dict[str, float] = {}
        for _ in range(rng.randint(1, 3)):
            shocks[f"N{rng.randrange(count):02d}"] = -rng.randint(5, 35)
        result = run_transmission_sensitivity(nodes, edges, shocks, scales=["0.5", "0.75", "1", "1.25", "1.5"])
        feasible_rates.append(result["feasible_count"] / result["scenario_count"])
        percent_range = result["portfolio_ranges"]["net_change_percent"]
        portfolio_widths.append(percent_range["max"] - percent_range["min"])
        widths = [row["max_shock_percent"] - row["min_shock_percent"] for row in result["node_shock_ranges"]]
        node_widths.append(mean(widths) if widths else 0.0)
        reference_losses.append(max(0.0, -result["reference"]["net_change_percent"]))
    return {
        "case_count": cases,
        "seed": seed,
        "mean_feasible_scenario_rate": round(mean(feasible_rates), 8),
        "mean_portfolio_net_change_envelope_width_percentage_points": round(mean(portfolio_widths), 8),
        "mean_node_shock_envelope_width_percentage_points": round(mean(node_widths), 8),
        "mean_reference_loss_percent": round(mean(reference_losses), 8),
        "interpretation": "Synthetic seeded scenarios demonstrate coefficient-scale sensitivity only; no accuracy or real-world risk claim.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark transmission sensitivity on seeded cyclic graphs.")
    parser.add_argument("--cases", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261201)
    args = parser.parse_args()
    print(json.dumps(run_benchmark(args.cases, args.seed), indent=2))


if __name__ == "__main__":
    main()
