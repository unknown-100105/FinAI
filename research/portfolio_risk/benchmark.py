"""Deterministic inverse/forward stress ablation benchmark (no network)."""
from __future__ import annotations
import argparse
import json
import random
import time
from portfolio.stress_test import run_stress_test
from research.portfolio_risk import reverse_stress_test

_VARIANTS = ("market_only", "market_sector", "market_asset_class", "all_layers")


def run(cases: int = 100, seed: int = 20261201) -> dict[str, object]:
    if cases <= 0:
        raise ValueError("cases must be positive")
    rng = random.Random(seed)
    ablation = {name: {"cases": 0, "max_abs_error_pp": 0.0, "sum_abs_error_pp": 0.0, "solver_ms": 0.0} for name in _VARIANTS}
    for case_index in range(cases):
        variant = _VARIANTS[case_index % len(_VARIANTS)]
        sector_names = ["Technology", "Financials", "Consumer", "Healthcare"]
        assets = []
        for index in range(rng.randint(3, 12)):
            sector = rng.choice(sector_names)
            assets.append({
                "name": f"Position-{index}",
                "quantity": rng.randint(1, 50),
                "current_price": rng.randint(20, 1500),
                "sector": sector,
                "asset_class": "Equity",
            })
        generated_sector_shocks = {sector: -rng.randint(0, 12) for sector in set(a["sector"] for a in assets)}
        generated_class_shocks = {"Equity": -rng.randint(0, 4)}
        generated_holding_shocks = {a["name"]: -rng.randint(0, 4) for a in assets if rng.random() < 0.35}
        sector_shocks = generated_sector_shocks if variant in ("market_sector", "all_layers") else {}
        class_shocks = generated_class_shocks if variant in ("market_asset_class", "all_layers") else {}
        holding_shocks = generated_holding_shocks if variant == "all_layers" else {}
        market = -rng.randint(5, 85)
        forward = run_stress_test(assets, "round-trip", market, sector_shocks, class_shocks, holding_shocks)
        baseline = forward["baseline_total_value"]
        loss_percent = (baseline - forward["stressed_total_value"]) / baseline * 100
        started = time.perf_counter()
        reverse = reverse_stress_test(assets, loss_percent, "round-trip", sector_shocks, class_shocks, holding_shocks)
        elapsed_ms = (time.perf_counter() - started) * 1000
        error = abs(reverse["required_market_shock_percent"] - market)
        stats = ablation[variant]
        stats["cases"] += 1
        stats["max_abs_error_pp"] = max(stats["max_abs_error_pp"], error)
        stats["sum_abs_error_pp"] += error
        stats["solver_ms"] += elapsed_ms
        if error > 0.001:
            raise AssertionError(f"{variant}: inverse solver error {error:.6f} pp exceeds 0.001")
    for stats in ablation.values():
        count = stats["cases"]
        stats["mean_abs_error_pp"] = round(stats.pop("sum_abs_error_pp") / count, 8) if count else None
        stats["max_abs_error_pp"] = round(stats["max_abs_error_pp"], 8)
        stats["mean_solver_ms"] = round(stats["solver_ms"] / count, 4) if count else None
        stats["solver_ms"] = round(stats.pop("solver_ms"), 4)
    return {"cases": cases, "seed": seed, "tolerance_pp": 0.001, "ablation": ablation}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261201)
    args = parser.parse_args()
    if args.cases <= 0:
        parser.error("--cases must be positive")
    print(json.dumps(run(args.cases, args.seed), indent=2))
