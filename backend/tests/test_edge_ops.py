"""Tests for logic.handlers.edge_ops — relationship type validation."""
import unittest

from logic.handlers.edge_ops import _validate_rel_type


class TestValidateRelType(unittest.TestCase):
    """Verify the Cypher injection defense-in-depth whitelist."""

    def test_valid_types(self):
        self.assertEqual(_validate_rel_type("FUELS"), "FUELS")
        self.assertEqual(_validate_rel_type("BLOCKS"), "BLOCKS")
        self.assertEqual(_validate_rel_type("BOOSTS"), "BOOSTS")
        self.assertEqual(_validate_rel_type("ARCHIVES"), "ARCHIVES")
        self.assertEqual(_validate_rel_type("RELATED_TO"), "RELATED_TO")

    def test_case_insensitive(self):
        self.assertEqual(_validate_rel_type("fuels"), "FUELS")
        self.assertEqual(_validate_rel_type("Blocks"), "BLOCKS")

    def test_strips_whitespace(self):
        self.assertEqual(_validate_rel_type("  FUELS  "), "FUELS")

    def test_invalid_type_raises(self):
        with self.assertRaises(RuntimeError):
            _validate_rel_type("DROP_DATABASE")

    def test_injection_attempt_raises(self):
        with self.assertRaises(RuntimeError):
            _validate_rel_type("FUELS]->(x) DELETE x//")

    def test_empty_string_raises(self):
        with self.assertRaises(RuntimeError):
            _validate_rel_type("")

    def test_unknown_type_raises(self):
        with self.assertRaises(RuntimeError):
            _validate_rel_type("LIKES")


if __name__ == "__main__":
    unittest.main()
