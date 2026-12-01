"""Deterministic inverse/forward stress round-trip benchmark (no network)."""
from __future__ import annotations
import argparse
import random
from portfolio.stress_test import run_stress_test
from research.portfolio_risk import reverse_stress_test


def run(cases: int = 100, seed: int = 20261201) -> dict[str, float | int]:
    if cases <= 0:
        raise ValueError("cases must be positive")
    rng = random.Random(seed)
    max_abs_error = 0.0
    sum_abs_error = 0.0
    for _ in range(cases):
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
        sector_shocks = {sector: -rng.randint(0, 12) for sector in set(a["sector"] for a in assets)}
        class_shocks = {"Equity": -rng.randint(0, 4)}
        holding_shocks = {a["name"]: -rng.randint(0, 4) for a in assets if rng.random() < 0.35}
        market = -rng.randint(5, 85)
        forward = run_stress_test(assets, "round-trip", market, sector_shocks, class_shocks, holding_shocks)
        baseline = forward["baseline_total_value"]
        loss_percent = (baseline - forward["stressed_total_value"]) / baseline * 100
        reverse = reverse_stress_test(assets, loss_percent, "round-trip", sector_shocks, class_shocks, holding_shocks)
        error = abs(reverse["required_market_shock_percent"] - market)
        max_abs_error = max(max_abs_error, error)
        sum_abs_error += error
        if error > 0.001:
            raise AssertionError(f"Inverse solver error {error:.6f} percentage points exceeds 0.001")
    return {"cases": cases, "seed": seed, "max_absolute_market_shock_error_pp": round(max_abs_error, 6), "mean_absolute_market_shock_error_pp": round(sum_abs_error / cases, 6), "tolerance_pp": 0.001}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20261201)
    args = parser.parse_args()
    if args.cases <= 0:
        parser.error("--cases must be positive")
    print(run(args.cases, args.seed))
