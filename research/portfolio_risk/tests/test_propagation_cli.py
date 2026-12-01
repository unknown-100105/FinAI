"""CLI contract test for the JSON graph-propagation example."""
import json
import subprocess
import sys
from pathlib import Path
import unittest


class PropagationCliTests(unittest.TestCase):
    def test_example_cli_outputs_json_with_propagation_trace(self):
        root = Path(__file__).resolve().parents[3]
        example = root / "research" / "portfolio_risk" / "examples" / "dag_propagation.json"
        result = subprocess.run(
            [sys.executable, "-m", "research.portfolio_risk.propagation", "--input", str(example)],
            cwd=root, capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["scenario_name"], "Illustrative supplier and credit shock")
        self.assertEqual(payload["node_count"], 4)
        self.assertEqual(payload["edge_count"], 4)
        self.assertTrue(payload["positions"])
        self.assertTrue(payload["xai"]["limitations"])

    def test_cli_rejects_unknown_fields(self):
        root = Path(__file__).resolve().parents[3]
        with __import__("tempfile").TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.json"
            path.write_text(json.dumps({"nodes": [{"id": "A", "value": 10}], "edges": [], "direct_shocks": {}, "surprise": True}), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "research.portfolio_risk.propagation", "--input", str(path)],
                cwd=root, capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("unknown scenario fields", result.stderr)


if __name__ == "__main__":
    unittest.main()
