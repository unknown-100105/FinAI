import unittest

from research.semantic_ir.model import Entity, SemanticFrame
from research.semantic_ir.paninian_roles import (
    RoleMappingError,
    event_from_paninian_roles,
    map_paninian_roles,
)
from research.semantic_ir.validation import validate_frame


class PaninianRoleAdapterTests(unittest.TestCase):
    def test_maps_six_karaka_like_roles_to_semantic_ir(self):
        mapped = map_paninian_roles({
            "karta": "@user",
            "karma": "@investment",
            "karana": "@bank_account",
            "sampradana": "@fund",
            "apadana": "@cash",
            "adhikarana": "@account",
        })
        self.assertEqual(mapped, {
            "agent": "@user",
            "object": "@investment",
            "instrument": "@bank_account",
            "recipient": "@fund",
            "source": "@cash",
            "location": "@account",
        })

    def test_devanagari_labels_map_to_same_slots_as_transliterated_labels(self):
        transliterated = map_paninian_roles({"karta": "@user", "karma": "@asset", "karana": "cash"})
        devanagari = map_paninian_roles({"कर्ता": "@user", "कर्म": "@asset", "करण": "cash"})
        self.assertEqual(transliterated, devanagari)

    def test_rejects_unknown_role_instead_of_dropping_it(self):
        with self.assertRaisesRegex(RoleMappingError, "unsupported role"):
            map_paninian_roles({"karta": "@user", "unknown": "value"})

    def test_rejects_alias_collisions(self):
        with self.assertRaisesRegex(RoleMappingError, "duplicate role alias"):
            map_paninian_roles({"karta": "@user", "कर्ता": "@another"})

    def test_rejects_empty_role_value(self):
        with self.assertRaisesRegex(RoleMappingError, "must not be empty"):
            map_paninian_roles({"karma": ""})

    def test_adapter_builds_valid_semantic_frame_event(self):
        event = event_from_paninian_roles(
            "e1", "investment",
            {"karta": "@user", "karma": "@asset", "karana": "cash"},
            attributes={"amount": 5000, "currency": "INR"},
        )
        frame = SemanticFrame(
            entities=[
                Entity("user", "person", "User"),
                Entity("asset", "investment", "Investment"),
            ],
            events=[event],
        )
        self.assertEqual(validate_frame(frame, strict_roles=True), [])


if __name__ == "__main__":
    unittest.main()
