"""Tests for logic.pulse_scheduler — cadence calculation."""
import unittest
from datetime import datetime

from logic.pulse_scheduler import _advance_next_at


class TestAdvanceNextAt(unittest.TestCase):
    """Ensure cadence parsing works for all supported intervals."""

    def test_daily(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        result = _advance_next_at("daily", now)
        self.assertEqual(result, datetime(2026, 1, 2, 12, 0, 0).isoformat())

    def test_hourly(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        result = _advance_next_at("hourly", now)
        self.assertEqual(result, datetime(2026, 1, 1, 13, 0, 0).isoformat())

    def test_weekly(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        result = _advance_next_at("weekly", now)
        self.assertEqual(result, datetime(2026, 1, 8, 12, 0, 0).isoformat())

    def test_monthly(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        result = _advance_next_at("monthly", now)
        self.assertEqual(result, datetime(2026, 1, 31, 12, 0, 0).isoformat())

    def test_default_cadence(self):
        now = datetime(2026, 1, 1)
        result = _advance_next_at("", now)
        self.assertEqual(result, datetime(2026, 1, 2).isoformat())

    def test_none_cadence(self):
        now = datetime(2026, 1, 1)
        result = _advance_next_at(None, now)
        self.assertEqual(result, datetime(2026, 1, 2).isoformat())

    def test_every_hour_variant(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        result = _advance_next_at("every hour", now)
        self.assertEqual(result, datetime(2026, 1, 1, 13, 0, 0).isoformat())

    def test_case_insensitive(self):
        now = datetime(2026, 1, 1, 12, 0, 0)
        result = _advance_next_at("WEEKLY", now)
        self.assertEqual(result, datetime(2026, 1, 8, 12, 0, 0).isoformat())


if __name__ == "__main__":
    unittest.main()
