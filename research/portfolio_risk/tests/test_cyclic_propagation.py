"""Dependency-free tests for bounded cyclic stress propagation."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from research.portfolio_risk.cyclic_propagation import run_cyclic_propagation
from research.portfolio_risk.cyclic_propagation_benchmark import run_benchmark


class CyclicPropagationTests(unittest.TestCase):
    def test_two_node_feedback_matches_closed_form(self):
        result = run_cyclic_propagation(
            [{"id": "A", "value": 100}, {"id": "B", "value": 100}],
            [{"source": "A", "target": "B", "transmission_percent": 50},
             {"source": "B", "target": "A", "transmission_percent": 40}],
            {"A": -40},
        )
        by_id = {row["id"]: row for row in result["positions"]}
        self.assertAlmostEqual(by_id["A"]["final_shock_percent"], -50, places=5)
        self.assertAlmostEqual(by_id["B"]["final_shock_percent"], -25, places=5)
        self.assertLessEqual(result["final_max_delta_percent"], result["tolerance_percent"])
        self.assertGreater(result["iterations"], 1)

    def test_cycle_is_supported_and_trace_is_explainable(self):
        nodes = [{"id": "Bank", "value": 100}, {"id": "Payments", "value": 100}, {"id": "Retail", "value": 100}]
        edges = [{"source": "Bank", "target": "Payments", "transmission_percent": 50, "relation": "credit"},
                 {"source": "Payments", "target": "Retail", "transmission_percent": 50, "relation": "services"},
                 {"source": "Retail", "target": "Bank", "transmission_percent": 20, "relation": "settlement"}]
        result = run_cyclic_propagation(nodes, edges, {"Bank": -40})
        by_id = {row["id"]: row for row in result["positions"]}
        self.assertLess(by_id["Bank"]["final_shock_percent"], -40)
        self.assertTrue(by_id["Bank"]["propagation_trace"]["incoming_contributions"])
        self.assertEqual(result["status"], "CONVERGED")
        self.assertTrue(any("not causal discovery" in x for x in result["xai"]["limitations"]))

    def test_no_edges_matches_direct_shocks_in_one_iteration(self):
        result = run_cyclic_propagation([{"id": "A", "value": 100}, {"id": "B", "value": 100}], [], {"A": -20})
        by_id = {row["id"]: row for row in result["positions"]}
        self.assertEqual(by_id["A"]["final_shock_percent"], -20)
        self.assertEqual(by_id["B"]["final_shock_percent"], 0)
        self.assertEqual(result["iterations"], 1)

    def test_positive_shocks_and_clipping(self):
        result = run_cyclic_propagation([{"id": "A", "value": 100}, {"id": "B", "value": 100}],
            [{"source": "A", "target": "B", "transmission_percent": 30}], {"A": 100, "B": 80})
        by_id = {row["id"]: row for row in result["positions"]}
        self.assertEqual(by_id["A"]["final_shock_percent"], 100)
        self.assertEqual(by_id["B"]["final_shock_percent"], 100)
        self.assertTrue(by_id["B"]["propagation_trace"]["cap_applied"])

    def test_result_is_independent_of_input_order(self):
        nodes = [{"id": "A", "value": 100}, {"id": "B", "value": 200}, {"id": "C", "value": 300}]
        edges = [{"source": "A", "target": "B", "transmission_percent": 30},
                 {"source": "B", "target": "C", "transmission_percent": 30},
                 {"source": "C", "target": "A", "transmission_percent": 30}]
        first = run_cyclic_propagation(nodes, edges, {"A": -20})
        second = run_cyclic_propagation(list(reversed(nodes)), list(reversed(edges)), {"a": -20})
        self.assertEqual(first["positions"], second["positions"])
        self.assertEqual(first["iterations"], second["iterations"])

    def test_incoming_coefficients_must_remain_below_contraction_limit(self):
        nodes = [{"id": "A", "value": 100}, {"id": "B", "value": 100}, {"id": "C", "value": 100}]
        edges = [{"source": "A", "target": "C", "transmission_percent": 60},
                 {"source": "B", "target": "C", "transmission_percent": 40}]
        with self.assertRaisesRegex(ValueError, "at most 90%"):
            run_cyclic_propagation(nodes, edges, {})
        edges[1]["transmission_percent"] = 30
        edges.append({"source": "C", "target": "A", "transmission_percent": 10})
        result = run_cyclic_propagation(nodes, edges, {"A": -10})
        self.assertEqual(result["status"], "CONVERGED")

    def test_duplicate_ids_edges_self_edges_and_unknowns_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate node"):
            run_cyclic_propagation([{"id": "A", "value": 1}, {"id": "a", "value": 2}], [], {})
        nodes = [{"id": "A", "value": 100}, {"id": "B", "value": 100}]
        duplicate = [{"source": "A", "target": "B", "transmission_percent": 10},
                    {"source": "a", "target": "b", "transmission_percent": 10}]
        with self.assertRaisesRegex(ValueError, "duplicate edge"):
            run_cyclic_propagation(nodes, duplicate, {})
        with self.assertRaisesRegex(ValueError, "self-edges"):
            run_cyclic_propagation(nodes, [{"source": "A", "target": "A", "transmission_percent": 10}], {})
        with self.assertRaisesRegex(ValueError, "unknown node"):
            run_cyclic_propagation(nodes, [], {"unknown": -10})
        with self.assertRaisesRegex(ValueError, "unknown node"):
            run_cyclic_propagation(nodes, [{"source": "A", "target": "missing", "transmission_percent": 10}], {})

    def test_nonfinite_out_of_range_and_bad_labels_rejected(self):
        for val in (float("nan"), float("inf"), -1, "1e30"):
            with self.assertRaises(ValueError):
                run_cyclic_propagation([{"id": "A", "value": val}], [], {})
        nodes = [{"id": "A", "value": 100}, {"id": "B", "value": 100}]
        for shock in (-101, 101, float("nan")):
            with self.assertRaises(ValueError):
                run_cyclic_propagation(nodes, [], {"A": shock})
        for coefficient in (-1, 101, float("nan")):
            with self.assertRaises(ValueError):
                run_cyclic_propagation(nodes, [{"source": "A", "target": "B", "transmission_percent": coefficient}], {})
        with self.assertRaisesRegex(ValueError, "relation"):
            run_cyclic_propagation(nodes, [{"source": "A", "target": "B", "transmission_percent": 10, "relation": " "}], {})

    def test_limits_tolerance_and_iteration_validation(self):
        with self.assertRaisesRegex(ValueError, "nodes must contain"):
            run_cyclic_propagation([], [], {})
        nodes = [{"id": "A", "value": 1}, {"id": "B", "value": 1}]
        with self.assertRaisesRegex(ValueError, "edges must contain"):
            run_cyclic_propagation(nodes, [{}] * 501, {})
        for tolerance in (0, -1, 0.1, float("nan")):
            with self.assertRaises(ValueError):
                run_cyclic_propagation(nodes, [], {}, tolerance_percent=tolerance)
        for iters in (0, 1001, True, 1.5):
            with self.assertRaises(ValueError):
                run_cyclic_propagation(nodes, [], {}, max_iterations=iters)

    def test_nonconvergence_is_reported_not_silently_returned(self):
        nodes = [{"id": "A", "value": 100}, {"id": "B", "value": 100}]
        edges = [{"source": "A", "target": "B", "transmission_percent": 50},
                 {"source": "B", "target": "A", "transmission_percent": 40}]
        with self.assertRaisesRegex(ValueError, "did not converge"):
            run_cyclic_propagation(nodes, edges, {"A": -40}, max_iterations=1)

    def test_input_objects_are_not_mutated(self):
        nodes = [{"id": "A", "value": 100}, {"id": "B", "value": 100}]
        edges = [{"source": "A", "target": "B", "transmission_percent": 20}]
        shocks = {"A": -10}
        run_cyclic_propagation(nodes, edges, shocks)
        self.assertEqual(nodes[0]["value"], 100)
        self.assertEqual(edges[0]["transmission_percent"], 20)
        self.assertEqual(shocks["A"], -10)

    def test_cli_json_fixture(self):
        root = Path(__file__).resolve().parents[1]
        fixture = root / "examples" / "cyclic_propagation.json"
        module = root / "cyclic_propagation.py"
        proc = subprocess.run([sys.executable, str(module), "--input", str(fixture)], cwd=root.parent.parent,
            capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        parsed = json.loads(proc.stdout)
        self.assertEqual(parsed["status"], "CONVERGED")
        self.assertGreater(parsed["iterations"], 1)

    def test_seeded_benchmark_is_reproducible_except_runtime(self):
        a = run_benchmark(cases=8, seed=7)
        b = run_benchmark(cases=8, seed=7)
        for key in set(a) - {"observed_mean_runtime_ms"}:
            self.assertEqual(a[key], b[key])
        self.assertEqual(a["case_count"], 8)
        self.assertGreater(a["mean_iterations"], 0)


if __name__ == "__main__":
    unittest.main()
