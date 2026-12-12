"""Dependency-free tests for the isolated directed stress propagation model."""
import unittest

from research.portfolio_risk.propagation import run_propagation


class PropagationTests(unittest.TestCase):
    def test_direct_shock_without_edges_matches_forward_sensitivity(self):
        result = run_propagation(
            [{"id": "equity", "value": 1000}, {"id": "debt", "value": 500}],
            [],
            {"EQUITY": -25},
        )
        self.assertEqual(result["baseline_total_value"], 1500.0)
        self.assertEqual(result["stressed_total_value"], 1250.0)
        self.assertEqual(result["net_change"], -250.0)
        by_id = {row["id"]: row for row in result["positions"]}
        self.assertEqual(by_id["equity"]["final_shock_percent"], -25.0)
        self.assertEqual(by_id["debt"]["final_shock_percent"], 0.0)

    def test_three_node_cascade_uses_final_upstream_shocks(self):
        result = run_propagation(
            [{"id": "A", "value": 100}, {"id": "B", "value": 100}, {"id": "C", "value": 100}],
            [
                {"source": "A", "target": "B", "transmission_percent": 50},
                {"source": "B", "target": "C", "transmission_percent": 50},
            ],
            {"A": -40},
        )
        by_id = {row["id"]: row for row in result["positions"]}
        self.assertEqual(by_id["A"]["final_shock_percent"], -40.0)
        self.assertEqual(by_id["B"]["final_shock_percent"], -20.0)
        self.assertEqual(by_id["C"]["final_shock_percent"], -10.0)
        self.assertEqual(result["stressed_total_value"], 230.0)
        self.assertEqual(result["gross_losses"], 70.0)
        self.assertEqual(result["net_change_percent"], -23.333333)

    def test_multi_parent_propagation_adds_contributions(self):
        result = run_propagation(
            [{"id": "A", "value": 100}, {"id": "B", "value": 100}, {"id": "C", "value": 100}],
            [
                {"source": "A", "target": "C", "transmission_percent": 50, "relation": "supply"},
                {"source": "B", "target": "C", "transmission_percent": 50, "relation": "credit"},
            ],
            {"A": -20, "B": -10},
        )
        c = next(row for row in result["positions"] if row["id"] == "C")
        self.assertEqual(c["propagation_trace"]["propagated_shock_percent"], -15.0)
        self.assertEqual(c["final_shock_percent"], -15.0)
        self.assertEqual(len(c["propagation_trace"]["incoming_contributions"]), 2)

    def test_shocks_clamp_at_negative_and_positive_bounds(self):
        result = run_propagation(
            [{"id": "A", "value": 100}, {"id": "B", "value": 100}],
            [{"source": "A", "target": "B", "transmission_percent": 100}],
            {"A": -80, "B": -50},
        )
        by_id = {row["id"]: row for row in result["positions"]}
        self.assertEqual(by_id["B"]["final_shock_percent"], -100.0)
        self.assertTrue(by_id["B"]["propagation_trace"]["cap_applied"])
        upside = run_propagation([{"id": "X", "value": 100}], [], {"X": 100})
        self.assertEqual(upside["stressed_total_value"], 200.0)

    def test_graph_order_is_deterministic_independent_of_input_order(self):
        nodes = [{"id": "C", "value": 100}, {"id": "A", "value": 100}, {"id": "B", "value": 100}]
        edges = [{"source": "B", "target": "C", "transmission_percent": 25}, {"source": "A", "target": "B", "transmission_percent": 50}]
        first = run_propagation(nodes, edges, {"A": -40})
        second = run_propagation(list(reversed(nodes)), list(reversed(edges)), {"a": -40})
        self.assertEqual(first["topological_order"], second["topological_order"])
        self.assertEqual(first["positions"], second["positions"])

    def test_unknown_shock_and_edge_node_are_rejected(self):
        nodes = [{"id": "A", "value": 100}]
        with self.assertRaisesRegex(ValueError, "unknown node"):
            run_propagation(nodes, [], {"missing": -10})
        with self.assertRaisesRegex(ValueError, "unknown node"):
            run_propagation(nodes, [{"source": "A", "target": "B", "transmission_percent": 10}], {})

    def test_cycles_self_edges_and_duplicate_edges_are_rejected(self):
        nodes = [{"id": "A", "value": 100}, {"id": "B", "value": 100}]
        with self.assertRaisesRegex(ValueError, "self-edges"):
            run_propagation(nodes, [{"source": "A", "target": "A", "transmission_percent": 50}], {})
        with self.assertRaisesRegex(ValueError, "duplicate edge"):
            run_propagation(nodes, [{"source": "A", "target": "B", "transmission_percent": 10}, {"source": "a", "target": "b", "transmission_percent": 20}], {})
        with self.assertRaisesRegex(ValueError, "cycle"):
            run_propagation(nodes, [{"source": "A", "target": "B", "transmission_percent": 50}, {"source": "B", "target": "A", "transmission_percent": 50}], {})

    def test_casefolded_duplicate_node_and_shock_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate node"):
            run_propagation([{"id": "A", "value": 1}, {"id": "a", "value": 2}], [], {})
        with self.assertRaisesRegex(ValueError, "duplicate direct shock"):
            run_propagation([{"id": "A", "value": 1}], [], {"A": -1, "a": -2})

    def test_bounds_and_nonfinite_values_are_rejected(self):
        nodes = [{"id": "A", "value": 100}]
        for value in (float("nan"), float("inf"), -1, "1e20"):
            with self.assertRaises(ValueError):
                run_propagation([{"id": "A", "value": value}], [], {})
        for shock in (-101, 101, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                run_propagation(nodes, [], {"A": shock})
        for coefficient in (-1, 101, float("nan")):
            with self.assertRaises(ValueError):
                run_propagation(nodes + [{"id": "B", "value": 10}], [{"source": "A", "target": "B", "transmission_percent": coefficient}], {})

    def test_limits_empty_inputs_and_invalid_labels(self):
        with self.assertRaisesRegex(ValueError, "nodes must contain"):
            run_propagation([], [], {})
        with self.assertRaisesRegex(ValueError, "edges must contain"):
            run_propagation([{"id": "A", "value": 1}], [{}] * 501, {})
        with self.assertRaisesRegex(ValueError, "scenario_name"):
            run_propagation([{"id": "A", "value": 1}], [], {}, " " * 2)
        with self.assertRaisesRegex(ValueError, "relation"):
            run_propagation([{"id": "A", "value": 1}, {"id": "B", "value": 1}], [{"source": "A", "target": "B", "transmission_percent": 1, "relation": ""}], {})

    def test_trace_discloses_model_limitations_and_loss_attribution(self):
        result = run_propagation(
            [{"id": "A", "value": 100}, {"id": "B", "value": 100}],
            [{"source": "A", "target": "B", "transmission_percent": 50}],
            {"A": -20},
        )
        self.assertEqual(result["positions"][0]["gross_loss_contribution_percent"], 66.6667)
        self.assertEqual(result["positions"][1]["gross_loss_contribution_percent"], 33.3333)
        limitations = result["xai"]["limitations"]
        self.assertTrue(any("not causal discovery" in item for item in limitations))
        self.assertTrue(any("user-supplied" in item for item in limitations))

    def test_output_is_independent_of_input_mutation(self):
        nodes = [{"id": "A", "value": 100}, {"id": "B", "value": 100}]
        edges = [{"source": "A", "target": "B", "transmission_percent": 20}]
        shocks = {"A": -10}
        run_propagation(nodes, edges, shocks)
        self.assertEqual(nodes[0]["value"], 100)
        self.assertEqual(edges[0]["transmission_percent"], 20)
        self.assertEqual(shocks["A"], -10)


if __name__ == "__main__":
    unittest.main()
