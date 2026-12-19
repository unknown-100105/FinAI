import unittest
from research.semantic_ir.model import Entity, Event, SemanticFrame
from research.semantic_ir.parse_structured import frame_from_mapping
from research.semantic_ir.validation import ValidationError, validate_frame


class SemanticIRTests(unittest.TestCase):
    def test_valid_entity_reference(self):
        frame = SemanticFrame(entities=[Entity("portfolio", "portfolio", "Portfolio")], events=[Event("e1", "analysis", {"object": "@portfolio"})])
        self.assertEqual(validate_frame(frame), [])
    def test_missing_reference_rejected(self):
        frame = SemanticFrame(events=[Event("e1", "analysis", {"object": "@missing"})])
        with self.assertRaises(ValidationError):
            validate_frame(frame)
    def test_duplicate_entity_ids_rejected(self):
        frame = SemanticFrame(entities=[Entity("x", "asset", "A"), Entity("x", "asset", "B")])
        with self.assertRaises(ValidationError):
            validate_frame(frame)
    def test_strict_unknown_role_rejected(self):
        frame = SemanticFrame(events=[Event("e1", "analysis", {"invented_role": "x"})])
        with self.assertRaises(ValidationError):
            validate_frame(frame, strict_roles=True)
    def test_non_strict_unknown_role_warns(self):
        frame = SemanticFrame(events=[Event("e1", "analysis", {"invented_role": "x"})])
        self.assertEqual(len(validate_frame(frame)), 1)
    def test_mapping_loader_validates(self):
        data = {"entities": [{"entity_id": "rate", "entity_type": "parameter", "canonical_name": "Rate"}], "events": [{"event_id": "e", "event_type": "calculation", "roles": {"rate": "@rate"}}]}
        self.assertEqual(len(frame_from_mapping(data).entities), 1)
    def test_empty_mapping_ok(self):
        self.assertEqual(frame_from_mapping({}).schema_version, "0.1")

if __name__ == "__main__":
    unittest.main()
