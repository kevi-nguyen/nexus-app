"""Tests for logic.action_executor — helper functions and handler dispatch."""
import unittest
import json

# Test the module-level helper functions that don't require a database.
from logic.handlers._shared import (
    _extract_label,
    _parse_updates,
    _sanitize_properties,
    _severity_to_penalty,
    _to_property_value,
)
from logic.pulse_scheduler import _advance_next_at
from datetime import datetime


class TestToPropertyValue(unittest.TestCase):
    def test_primitives_pass_through(self):
        self.assertIsNone(_to_property_value(None))
        self.assertEqual(_to_property_value("hello"), "hello")
        self.assertEqual(_to_property_value(42), 42)
        self.assertEqual(_to_property_value(3.14), 3.14)
        self.assertTrue(_to_property_value(True))

    def test_flat_list_passes_through(self):
        result = _to_property_value(["a", "b", "c"])
        self.assertEqual(result, ["a", "b", "c"])

    def test_nested_list_serializes(self):
        result = _to_property_value([{"key": "val"}])
        self.assertIsInstance(result, str)
        parsed = json.loads(result)
        self.assertEqual(parsed, [{"key": "val"}])

    def test_dict_serializes(self):
        result = _to_property_value({"a": 1})
        self.assertIsInstance(result, str)

    def test_object_stringifies(self):
        result = _to_property_value(object)
        self.assertIsInstance(result, str)


class TestSanitizeProperties(unittest.TestCase):
    def test_clean_keys(self):
        result = _sanitize_properties({"valid_key": "val", "bad-key!": 42})
        self.assertIn("valid_key", result)
        self.assertIn("badkey", result)
        self.assertNotIn("bad-key!", result)

    def test_empty_key_skipped(self):
        result = _sanitize_properties({"!!!": "val"})
        self.assertEqual(result, {})

    def test_none_input(self):
        result = _sanitize_properties(None)
        self.assertEqual(result, {})


class TestExtractLabel(unittest.TestCase):
    def test_extracts_non_entity(self):
        self.assertEqual(_extract_label(["Entity", "ANCHOR"]), "ANCHOR")

    def test_entity_only(self):
        self.assertEqual(_extract_label(["Entity"]), "Entity")

    def test_empty_list(self):
        self.assertEqual(_extract_label([]), "Entity")


class TestParseUpdates(unittest.TestCase):
    def test_valid_json(self):
        result = _parse_updates('[{"msg": "hello"}]')
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["msg"], "hello")

    def test_invalid_json(self):
        result = _parse_updates("not-json")
        self.assertEqual(result, [])

    def test_none(self):
        result = _parse_updates(None)
        self.assertEqual(result, [])

    def test_existing_list(self):
        result = _parse_updates([{"a": 1}])
        self.assertEqual(len(result), 1)


class TestSeverityToPenalty(unittest.TestCase):
    def test_string_severities(self):
        self.assertAlmostEqual(_severity_to_penalty("low"), 0.15)
        self.assertAlmostEqual(_severity_to_penalty("medium"), 0.35)
        self.assertAlmostEqual(_severity_to_penalty("high"), 0.6)
        self.assertAlmostEqual(_severity_to_penalty("critical"), 0.8)

    def test_numeric_severity(self):
        result = _severity_to_penalty(5)
        self.assertAlmostEqual(result, 0.5)

    def test_capped_at_0_9(self):
        result = _severity_to_penalty(100)
        self.assertLessEqual(result, 0.9)

    def test_unknown_string(self):
        result = _severity_to_penalty("banana")
        self.assertEqual(result, 0.2)


class TestAdvanceNextAt(unittest.TestCase):
    def test_daily(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        result = _advance_next_at("daily", now)
        expected = datetime(2026, 1, 2, 12, 0, 0).isoformat()
        self.assertEqual(result, expected)

    def test_hourly(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        result = _advance_next_at("hourly", now)
        expected = datetime(2026, 1, 1, 13, 0, 0).isoformat()
        self.assertEqual(result, expected)

    def test_weekly(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        result = _advance_next_at("weekly", now)
        expected = datetime(2026, 1, 8, 12, 0, 0).isoformat()
        self.assertEqual(result, expected)

    def test_monthly(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        result = _advance_next_at("monthly", now)
        expected = datetime(2026, 1, 31, 12, 0, 0).isoformat()
        self.assertEqual(result, expected)

    def test_default_cadence(self):
        now = datetime(2026, 1, 1)
        result = _advance_next_at("", now)
        expected = datetime(2026, 1, 2).isoformat()
        self.assertEqual(result, expected)


if __name__ == "__main__":
    unittest.main()
