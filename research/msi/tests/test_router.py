import unittest

from research.msi import RouteSpec, RouteUnavailable, TaskProfile, select_route


class MinimumSufficientIntelligenceTests(unittest.TestCase):
    def test_calculation_selects_deterministic_path(self):
        plan = select_route(TaskProfile(frozenset({"calculation"})))
        self.assertEqual(plan.route_id, "deterministic_math")
        self.assertTrue(plan.local_only)
        self.assertEqual(plan.cost_units, 0)

    def test_simple_search_selects_lexical_route(self):
        plan = select_route(TaskProfile(frozenset({"retrieval", "evidence"})))
        self.assertEqual(plan.route_id, "lexical_search")

    def test_semantic_search_selects_hybrid_route(self):
        plan = select_route(TaskProfile(frozenset({"retrieval", "evidence", "semantic"})))
        self.assertEqual(plan.route_id, "hybrid_search")

    def test_generation_is_local_by_default(self):
        plan = select_route(TaskProfile(frozenset({"generation"})))
        self.assertEqual(plan.route_id, "local_generation")
        self.assertTrue(plan.local_only)

    def test_evidence_and_synthesis_selects_local_retrieval_pipeline(self):
        plan = select_route(TaskProfile(frozenset({"retrieval", "evidence", "generation", "synthesis"})))
        self.assertEqual(plan.route_id, "local_retrieval_synthesis")
        self.assertIn("Verify source relevance, provenance, and freshness.", plan.verification_steps)
        self.assertIn("Check generated claims against available evidence and known limits.", plan.verification_steps)

    def test_causal_synthesis_selects_local_causal_pipeline(self):
        plan = select_route(TaskProfile(frozenset({"causal", "simulation", "generation", "synthesis"}), safety_sensitive=True))
        self.assertEqual(plan.route_id, "local_causal_synthesis")
        self.assertIn("Review causal assumptions and sensitivity; do not treat scenarios as forecasts.", plan.verification_steps)
        self.assertIn("Apply policy checks and human review before any consequential use.", plan.verification_steps)

    def test_cloud_routes_are_opt_in_and_can_be_injected(self):
        cloud = RouteSpec("cloud_only", frozenset({"generation", "cloud"}), 1, 10, False)
        with self.assertRaises(RouteUnavailable):
            select_route(TaskProfile(frozenset({"generation", "cloud"})), routes=(cloud,))
        plan = select_route(TaskProfile(frozenset({"generation", "cloud"}), allow_cloud=True), routes=(cloud,))
        self.assertEqual(plan.route_id, "cloud_only")
        self.assertFalse(plan.local_only)

    def test_cost_and_latency_limits_are_respected(self):
        with self.assertRaises(RouteUnavailable):
            select_route(TaskProfile(frozenset({"retrieval", "evidence", "semantic"}), max_cost_units=0))
        plan = select_route(TaskProfile(frozenset({"retrieval", "evidence", "semantic"}), max_latency_ms=30))
        self.assertEqual(plan.route_id, "hybrid_search")

    def test_unavailable_capability_fails_closed(self):
        with self.assertRaises(RouteUnavailable):
            select_route(TaskProfile(frozenset({"quantum_forecast"})))

    def test_route_tie_break_is_deterministic(self):
        routes = (
            RouteSpec("zeta", frozenset({"local", "generation"}), 1, 5, True),
            RouteSpec("alpha", frozenset({"local", "generation"}), 1, 5, True),
        )
        plan = select_route(TaskProfile(frozenset({"generation"})), routes=routes)
        self.assertEqual(plan.route_id, "alpha")

    def test_invalid_profile_and_route_types_are_rejected(self):
        with self.assertRaises(TypeError):
            TaskProfile("generation")
        with self.assertRaises(ValueError):
            TaskProfile(frozenset())
        with self.assertRaises(ValueError):
            TaskProfile(frozenset({"generation"}), max_cost_units=-1)
        with self.assertRaises(TypeError):
            select_route(TaskProfile(frozenset({"generation"})), routes=(object(),))
        with self.assertRaises(ValueError):
            TaskProfile(frozenset({" "}))
        with self.assertRaises(ValueError):
            RouteSpec("bad_cost", frozenset({"generation"}), 1.5, 5, True)


if __name__ == "__main__":
    unittest.main()
