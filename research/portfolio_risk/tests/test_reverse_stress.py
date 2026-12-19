"""Dependency-free tests for the isolated reverse-stress solver."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from research.portfolio_risk import reverse_stress_test
from portfolio.stress_test import run_stress_test



def assets():
    return [
        {"name": "Equity", "quantity": 10, "current_price": 100, "sector": "Technology", "asset_class": "Equity"},
        {"name": "Debt", "quantity": 5, "current_price": 200, "sector": "Fixed income", "asset_class": "Debt"},
    ]



class ReverseStressTests(unittest.TestCase):
    def test_uniform_portfolio_target_maps_to_uniform_market_shock(self):
        positions = [{"name": "A", "quantity": 2, "current_price": 100}, {"name": "B", "quantity": 1, "current_price": 200}]
        result = reverse_stress_test(positions, 25)
        self.assertAlmostEqual(result["required_market_shock_percent"], -25, places=5)
        self.assertAlmostEqual(result["achieved_loss_percent"], 25, places=5)

    def test_fixed_sector_and_holding_shocks_are_accounted_for(self):
        result = reverse_stress_test(assets(), 30, sector_shocks={"technology": -10}, holding_shocks={"equity": -5})
        self.assertAlmostEqual(result["required_market_shock_percent"], -22.5, places=5)
        self.assertAlmostEqual(result["achieved_portfolio_value"], result["target_portfolio_value"], places=2)

    def test_round_trip_against_forward_engine(self):
        market_shock = -32.75
        sector = {"Technology": -7.5}
        asset_class = {"Equity": -3.25}
        holding = {"Debt": -2.0}
        forward = run_stress_test(assets(), "round trip", market_shock, sector, asset_class, holding)
        baseline = forward["baseline_total_value"]
        target_loss = (baseline - forward["stressed_total_value"]) / baseline * 100
        inverse = reverse_stress_test(assets(), target_loss, "round trip", sector, asset_class, holding)
        self.assertAlmostEqual(inverse["required_market_shock_percent"], market_shock, delta=0.001)
        self.assertAlmostEqual(inverse["achieved_portfolio_value"], forward["stressed_total_value"], delta=0.02)

    def test_decimal_baseline_is_not_display_rounded_before_solver(self):
        result = reverse_stress_test([{"name": "Fractional", "quantity": "1", "current_price": "100.005"}], 10)
        self.assertAlmostEqual(result["required_market_shock_percent"], -10, places=5)

    def test_full_loss_boundary(self):
        result = reverse_stress_test([{"name": "A", "quantity": 1, "current_price": 50}], 100)
        self.assertEqual(result["required_market_shock_percent"], -100)
        self.assertEqual(result["achieved_portfolio_value"], 0)

    def test_target_unreachable_with_positive_fixed_shock(self):
        positions = [{"name": "A", "quantity": 1, "current_price": 100, "sector": "Tech"}]
        with self.assertRaisesRegex(ValueError, "unreachable"):
            reverse_stress_test(positions, 100, sector_shocks={"Tech": 20})

    def test_target_unreachable_with_narrow_bounds(self):
        with self.assertRaisesRegex(ValueError, "unreachable"):
            reverse_stress_test([{"name": "A", "quantity": 1, "current_price": 100}], 80, market_shock_bounds=(-50, 50))

    def test_zero_baseline_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "positive baseline"):
            reverse_stress_test([{"name": "Zero", "quantity": 0, "current_price": 100}], 10)

    def test_invalid_target_and_bounds(self):
        for target in (-1, 101, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                reverse_stress_test(assets(), target)
        for bounds in ((10, -10), (-101, 50), (-50, 101), (0,), (0, float("nan"))):
            with self.assertRaises(ValueError):
                reverse_stress_test(assets(), 10, market_shock_bounds=bounds)

    def test_json_cli_example_runs_from_repository_root(self):
        root = Path(__file__).resolve().parents[3]
        scenario = root / "research" / "portfolio_risk" / "examples" / "target_loss_25.json"
        script = root / "scripts" / "run_reverse_stress.py"
        completed = subprocess.run(
            [sys.executable, str(script), "--input", str(scenario)],
            cwd=root, capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["status"], "SOLVED")
        self.assertAlmostEqual(payload["required_market_shock_percent"], -21.5, places=5)

    def test_invalid_shock_taxonomy_reuses_forward_validator(self):
        with self.assertRaisesRegex(ValueError, "unknown sector"):
            reverse_stress_test(assets(), 10, sector_shocks={"unknown": -10})

    def test_duplicate_names_and_case_insensitive_shock(self):
        positions = [{"name": "X", "quantity": 1, "current_price": 100}, {"name": "x", "quantity": 2, "current_price": 100}]
        result = reverse_stress_test(positions, 10, holding_shocks={"X": -5})
        self.assertAlmostEqual(result["required_market_shock_percent"], -5, places=5)



if __name__ == "__main__":
    unittest.main()
