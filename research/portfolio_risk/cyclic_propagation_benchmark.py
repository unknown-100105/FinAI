"""Seeded synthetic direct-only vs cyclic-feedback sensitivity benchmark."""
from __future__ import annotations

import argparse
import json
import random
import time
from statistics import mean
from typing import Any

from .cyclic_propagation import run_cyclic_propagation


def run_benchmark(cases: int = 200, seed: int = 20261201) -> dict[str, Any]:
    if isinstance(cases, bool) or not isinstance(cases, int) or not 1 <= cases <= 5000:
        raise ValueError("cases must be an integer between 1 and 5000.")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer.")
    rng = random.Random(seed)
    direct_losses: list[float] = []
    cyclic_losses: list[float] = []
    iterations: list[int] = []
    deltas: list[float] = []
    node_counts: list[int] = []
    edge_counts: list[int] = []
    elapsed: list[float] = []
    for case in range(cases):
        count = rng.randint(6, 16)
        nodes = [{"id": f"N{index:02d}", "value": rng.randint(500, 15000)} for index in range(count)]
        # A ring ensures every scenario has a directed cycle. Incoming weights
        # remain small; extra links are added only while the 80% row bound holds.
        edges: list[dict[str, Any]] = []
        incoming = [0] * count
        for target in range(count):
            source = (target - 1) % count
            coefficient = rng.randint(8, 20)
            edges.append({"source": f"N{source:02d}", "target": f"N{target:02d}", "transmission_percent": coefficient, "relation": "ring"})
            incoming[target] += coefficient
        for target in range(count):
            for _ in range(rng.randint(0, 2)):
                source = rng.randrange(count)
                if source == target or any(e["source"] == f"N{source:02d}" and e["target"] == f"N{target:02d}" for e in edges):
                    continue
                coefficient = rng.randint(1, 8)
                if incoming[target] + coefficient <= 80:
                    edges.append({"source": f"N{source:02d}", "target": f"N{target:02d}", "transmission_percent": coefficient, "relation": "secondary"})
                    incoming[target] += coefficient
        direct_shocks = {f"N{rng.randrange(count):02d}": -rng.randint(5, 35) for _ in range(rng.randint(1, 3))}
        direct_result = run_cyclic_propagation(nodes, [], direct_shocks, scenario_name="Direct-only baseline")
        start = time.perf_counter()
        cyclic_result = run_cyclic_propagation(nodes, edges, direct_shocks, scenario_name="Synthetic cyclic stress")
        elapsed.append((time.perf_counter() - start) * 1000)
        direct_losses.append(max(0.0, -direct_result["net_change_percent"]))
        cyclic_losses.append(max(0.0, -cyclic_result["net_change_percent"]))
        iterations.append(cyclic_result["iterations"])
        deltas.append(cyclic_result["final_max_delta_percent"])
        node_counts.append(count)
        edge_counts.append(len(edges))
    return {
        "case_count": cases,
        "seed": seed,
        "mean_nodes": round(mean(node_counts), 4),
        "mean_edges": round(mean(edge_counts), 4),
        "mean_iterations": round(mean(iterations), 4),
        "max_iterations": max(iterations),
        "mean_direct_only_loss_percent": round(mean(direct_losses), 8),
        "mean_cyclic_loss_percent": round(mean(cyclic_losses), 8),
        "mean_incremental_loss_percent": round(mean(cyclic_losses) - mean(direct_losses), 8),
        "mean_final_delta_percent": round(mean(deltas), 12),
        "observed_mean_runtime_ms": round(mean(elapsed), 6),
        "disclaimer": "Seeded synthetic graphs and assumed coefficients only. Not an empirical risk model or prediction.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark cyclic stress propagation on seeded synthetic graphs.")
    parser.add_argument("--cases", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261201)
    args = parser.parse_args()
    print(json.dumps(run_benchmark(args.cases, args.seed), indent=2))


if __name__ == "__main__":
    main()
