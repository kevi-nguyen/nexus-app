"""Tests for models.user — Pydantic model validation and defaults."""
import unittest
from datetime import datetime, timezone

from models.user import (
    AIVerbosity,
    DefaultView,
    NotificationSettings,
    PrivacyMode,
    ProposalStyle,
    ThemeMode,
    User,
    UserPreferences,
)


class TestUserPreferences(unittest.TestCase):
    """Validate UserPreferences defaults and serialisation."""

    def test_defaults(self):
        prefs = UserPreferences()
        self.assertEqual(prefs.ai_verbosity, AIVerbosity.MEDIUM)
        self.assertEqual(prefs.proposal_style, ProposalStyle.AUTO)
        self.assertEqual(prefs.default_view, DefaultView.ORBIT)
        self.assertEqual(prefs.privacy_mode, PrivacyMode.LOCAL)
        self.assertEqual(prefs.theme, ThemeMode.DARK)
        self.assertTrue(prefs.notification_settings.enabled)

    def test_serialization_roundtrip(self):
        prefs = UserPreferences(ai_verbosity=AIVerbosity.LOW, theme=ThemeMode.LIGHT)
        json_str = prefs.model_dump_json()
        restored = UserPreferences.model_validate_json(json_str)
        self.assertEqual(restored.ai_verbosity, AIVerbosity.LOW)
        self.assertEqual(restored.theme, ThemeMode.LIGHT)
        # Unchanged defaults preserved
        self.assertEqual(restored.proposal_style, ProposalStyle.AUTO)

    def test_notification_settings_defaults(self):
        ns = NotificationSettings()
        self.assertTrue(ns.enabled)
        self.assertTrue(ns.pulse_reminders)
        self.assertTrue(ns.engine_decay_alerts)
        self.assertTrue(ns.proposal_notifications)


class TestUser(unittest.TestCase):
    """Validate User model creation and field constraints."""

    def test_default_creation(self):
        user = User()
        self.assertIsNotNone(user.user_id)
        self.assertEqual(user.username, "nexus_user")
        self.assertIsNone(user.display_name)
        self.assertIsNone(user.bio)
        self.assertFalse(user.is_deleted)
        self.assertIsInstance(user.created_at, datetime)
        self.assertIsInstance(user.preferences, UserPreferences)

    def test_custom_creation(self):
        user = User(
            user_id="test-uuid-123",
            username="alice",
            display_name="Alice",
            bio="Knowledge graph enthusiast",
            timezone="America/New_York",
        )
        self.assertEqual(user.user_id, "test-uuid-123")
        self.assertEqual(user.username, "alice")
        self.assertEqual(user.display_name, "Alice")
        self.assertEqual(user.timezone, "America/New_York")

    def test_uuid_uniqueness(self):
        u1 = User()
        u2 = User()
        self.assertNotEqual(u1.user_id, u2.user_id)

    def test_preferences_nested(self):
        user = User(
            preferences=UserPreferences(ai_verbosity=AIVerbosity.HIGH)
        )
        self.assertEqual(user.preferences.ai_verbosity, AIVerbosity.HIGH)
        # Other preferences still have defaults
        self.assertEqual(user.preferences.theme, ThemeMode.DARK)


if __name__ == "__main__":
    unittest.main()
