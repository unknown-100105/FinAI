"""Tests for the cyclic transmission sensitivity research candidate."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

from research.portfolio_risk.cyclic_sensitivity import run_transmission_sensitivity
from research.portfolio_risk.cyclic_sensitivity_benchmark import run_benchmark


def sample_graph():
    return (
        [{"id": "Bank", "value": 100}, {"id": "Payments", "value": 100}],
        [
            {"source": "Bank", "target": "Payments", "transmission_percent": 50, "relation": "credit"},
            {"source": "Payments", "target": "Bank", "transmission_percent": 40, "relation": "settlement"},
        ],
        {"Bank": -40},
    )


class CyclicSensitivityTests(unittest.TestCase):
    def test_scale_one_reference_and_range_summary(self):
        nodes, edges, shocks = sample_graph()
        result = run_transmission_sensitivity(nodes, edges, shocks, scales=["0.5", "1", "1.25"])
        self.assertEqual((result["scenario_count"], result["feasible_count"], result["infeasible_count"]), (3, 3, 0))
        self.assertEqual(result["reference"]["scale"], 1.0)
        self.assertAlmostEqual(result["reference"]["net_change_percent"], -37.5, places=6)
        bank = next(row for row in result["node_shock_ranges"] if row["id"] == "Bank")
        self.assertLess(bank["min_shock_percent"], bank["max_shock_percent"])
        change_range = result["portfolio_ranges"]["net_change_percent"]
        self.assertLess(change_range["min"], change_range["max"])
        self.assertTrue(result["xai"]["limitations"][0].startswith("Ranges are scenario envelopes"))

    def test_scale_order_is_canonical_and_results_repeat(self):
        nodes, edges, shocks = sample_graph()
        first = run_transmission_sensitivity(nodes, edges, shocks, scales=["1.25", "0.5", "1"])
        second = run_transmission_sensitivity(nodes, edges, shocks, scales=["0.5", "1", "1.25"])
        self.assertEqual([row["scale"] for row in first["scenarios"]], [0.5, 1.0, 1.25])
        self.assertEqual(first, second)

    def test_infeasible_scaled_scenario_is_explicit(self):
        nodes = [{"id": "A", "value": 100}, {"id": "B", "value": 100}]
        edges = [
            {"source": "B", "target": "A", "transmission_percent": 80, "relation": "x"},
            {"source": "A", "target": "B", "transmission_percent": 10, "relation": "y"},
        ]
        result = run_transmission_sensitivity(nodes, edges, {"A": -10}, scales=["1", "1.25"])
        self.assertEqual(result["feasible_count"], 1)
        self.assertEqual(result["infeasible_count"], 1)
        self.assertEqual(result["scenarios"][1]["status"], "INFEASIBLE")
        self.assertIn("90%", result["scenarios"][1]["reason"])

    def test_scale_upper_bound_two_is_accepted(self):
        result = run_transmission_sensitivity(
            [{"id": "Solo", "value": 100}], [], {"Solo": -10}, scales=["1", "2"]
        )
        self.assertEqual(result["feasible_count"], 2)
        self.assertEqual(result["scenarios"][1]["scale"], 2.0)
        self.assertEqual(result["scenarios"][1]["status"], "CONVERGED")

    def test_invalid_reference_graph_errors_not_silenced(self):
        nodes, edges, shocks = sample_graph()
        bad_edges = edges + [{"source": "Bank", "target": "Payments", "transmission_percent": 1}]
        with self.assertRaises(ValueError):
            run_transmission_sensitivity(nodes, bad_edges, shocks, scales=["1", "1.2"])

    def test_invalid_scales_rejected(self):
        nodes, edges, shocks = sample_graph()
        cases = [
            ["1", "1"], ["0.5", "1.1"], ["1", "NaN"], ["1", True],
            ["1", "2.1"], [], ["0.5"],
            ["0.5", "1", "2", "1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "1.7"],
        ]
        for scales in cases:
            with self.subTest(scales=scales), self.assertRaises(ValueError):
                run_transmission_sensitivity(nodes, edges, shocks, scales=scales)

    def test_zero_value_portfolio_is_safe(self):
        result = run_transmission_sensitivity([{"id": "A", "value": 0}], [], {"A": -10}, scales=["0.5", "1"])
        self.assertEqual(result["portfolio_ranges"]["net_change_percent"], {"min": 0.0, "max": 0.0})
        self.assertEqual(result["portfolio_ranges"]["net_change"], {"min": 0.0, "max": 0.0})

    def test_cli_example(self):
        package_dir = Path(__file__).resolve().parents[1]
        repository_root = package_dir.parents[1]
        example = package_dir / "examples" / "cyclic_sensitivity.json"
        completed = subprocess.run(
            [sys.executable, "-m", "research.portfolio_risk.cyclic_sensitivity", "--input", str(example), "--scales", "0.5,1,1.25"],
            cwd=repository_root,
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["scenario_count"], 3)
        self.assertEqual(payload["reference_scale"], 1.0)

    def test_seeded_benchmark_reproducible(self):
        self.assertEqual(run_benchmark(cases=5, seed=17), run_benchmark(cases=5, seed=17))


if __name__ == "__main__":
    unittest.main()
