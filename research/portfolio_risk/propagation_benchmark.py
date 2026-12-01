"""Seeded DAG propagation ablation against direct-only stress (no network)."""
from __future__ import annotations

import argparse
import json
import random
import time
from statistics import mean

from research.portfolio_risk.propagation import run_propagation


def run(cases: int = 200, seed: int = 20261201) -> dict[str, object]:
    if cases <= 0:
        raise ValueError("cases must be positive")
    rng = random.Random(seed)
    incremental_loss_percent: list[float] = []
    direct_loss_percent: list[float] = []
    cascade_loss_percent: list[float] = []
    runtime_ms: list[float] = []
    edge_counts: list[int] = []
    node_counts: list[int] = []
    for case in range(cases):
        count = rng.randint(5, 20)
        nodes = [{"id": f"n{index:02d}", "value": rng.randint(100, 100000)} for index in range(count)]
        edges = []
        # A guaranteed chain plus optional forward links makes a DAG with
        # variable fan-out while avoiding cycles by construction.
        for index in range(count - 1):
            edges.append({"source": nodes[index]["id"], "target": nodes[index + 1]["id"], "transmission_percent": rng.randint(10, 60), "relation": "chain"})
        for source in range(count):
            for target in range(source + 2, count):
                if rng.random() < 0.08:
                    edges.append({"source": nodes[source]["id"], "target": nodes[target]["id"], "transmission_percent": rng.randint(5, 35), "relation": "forward-link"})
        shocks = {nodes[index]["id"]: -rng.randint(5, 45) for index in rng.sample(range(count), rng.randint(1, min(4, count)))}
        started = time.perf_counter()
        direct = run_propagation(nodes, [], shocks, f"ablation-{case}")
        cascade = run_propagation(nodes, edges, shocks, f"cascade-{case}")
        runtime_ms.append((time.perf_counter() - started) * 1000)
        direct_loss = -direct["net_change_percent"]
        cascade_loss = -cascade["net_change_percent"]
        direct_loss_percent.append(direct_loss)
        cascade_loss_percent.append(cascade_loss)
        incremental_loss_percent.append(cascade_loss - direct_loss)
        edge_counts.append(len(edges))
        node_counts.append(count)
    return {
        "cases": cases,
        "seed": seed,
        "mean_node_count": round(mean(node_counts), 2),
        "mean_edge_count": round(mean(edge_counts), 2),
        "mean_direct_loss_percent": round(mean(direct_loss_percent), 6),
        "mean_propagated_loss_percent": round(mean(cascade_loss_percent), 6),
        "mean_incremental_loss_percent": round(mean(incremental_loss_percent), 6),
        "max_incremental_loss_percent": round(max(incremental_loss_percent), 6),
        "mean_runtime_ms": round(mean(runtime_ms), 4),
        "runtime_measurement": "CI runner timing; not a portable performance claim",
        "interpretation": "Synthetic directed dependencies increase or offset scenario loss according to supplied links and coefficients; this benchmark does not validate real-world causality or parameter calibration.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261201)
    args = parser.parse_args()
    if args.cases <= 0:
        parser.error("--cases must be positive")
    print(json.dumps(run(args.cases, args.seed), indent=2))
