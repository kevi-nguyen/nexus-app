"""Tests for repositories.user_repository — Neo4j CRUD operations."""
import unittest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime, timezone

from models.user import User, UserPreferences, AIVerbosity
from repositories.user_repository import UserRepository


class TestUserRepositoryGetById(unittest.IsolatedAsyncioTestCase):
    """Verify get_by_id behaviour."""

    @patch("repositories.user_repository.db_client")
    async def test_returns_user_when_found(self, mock_db):
        mock_db.execute_read = AsyncMock(return_value=[{
            "props": {
                "user_id": "test-123",
                "username": "alice",
                "display_name": "Alice",
                "preferences_json": UserPreferences().model_dump_json(),
                "created_at": datetime.now(timezone.utc),
                "last_active_at": datetime.now(timezone.utc),
                "is_deleted": False,
            }
        }])
        result = await UserRepository.get_by_id("test-123")
        self.assertIsNotNone(result)
        self.assertEqual(result.user_id, "test-123")
        self.assertEqual(result.username, "alice")

    @patch("repositories.user_repository.db_client")
    async def test_returns_none_when_not_found(self, mock_db):
        mock_db.execute_read = AsyncMock(return_value=[])
        result = await UserRepository.get_by_id("nonexistent")
        self.assertIsNone(result)


class TestUserRepositoryCreate(unittest.IsolatedAsyncioTestCase):
    """Verify create persistence."""

    @patch("repositories.user_repository.db_client")
    async def test_create_returns_user(self, mock_db):
        user = User(user_id="new-user", username="bob")
        mock_db.execute_write = AsyncMock(return_value=[{
            "props": {
                "user_id": "new-user",
                "username": "bob",
                "preferences_json": user.preferences.model_dump_json(),
                "created_at": user.created_at,
                "last_active_at": user.last_active_at,
                "is_deleted": False,
            }
        }])
        result = await UserRepository.create(user)
        self.assertEqual(result.user_id, "new-user")
        self.assertEqual(result.username, "bob")
        mock_db.execute_write.assert_called_once()


class TestUserRepositorySoftDelete(unittest.IsolatedAsyncioTestCase):
    """Verify soft-delete sets is_deleted flag."""

    @patch("repositories.user_repository.db_client")
    async def test_soft_delete_returns_true_on_success(self, mock_db):
        mock_db.execute_write = AsyncMock(return_value=[{"uid": "user-1"}])
        result = await UserRepository.soft_delete("user-1")
        self.assertTrue(result)

    @patch("repositories.user_repository.db_client")
    async def test_soft_delete_returns_false_when_not_found(self, mock_db):
        mock_db.execute_write = AsyncMock(return_value=[])
        result = await UserRepository.soft_delete("nonexistent")
        self.assertFalse(result)


class TestUserRepositoryPreferences(unittest.IsolatedAsyncioTestCase):
    """Verify preference serialization roundtrip."""

    def test_serialize_deserialize(self):
        prefs = UserPreferences(ai_verbosity=AIVerbosity.HIGH)
        json_str = UserRepository._serialize_preferences(prefs)
        restored = UserRepository._deserialize_preferences(json_str)
        self.assertEqual(restored.ai_verbosity, AIVerbosity.HIGH)

    def test_deserialize_none_returns_defaults(self):
        result = UserRepository._deserialize_preferences(None)
        self.assertEqual(result.ai_verbosity, AIVerbosity.MEDIUM)

    def test_deserialize_invalid_returns_defaults(self):
        result = UserRepository._deserialize_preferences("not-valid-json")
        self.assertEqual(result.ai_verbosity, AIVerbosity.MEDIUM)


if __name__ == "__main__":
    unittest.main()
