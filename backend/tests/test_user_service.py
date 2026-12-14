"""Tests for services.user_service — business logic layer."""
import unittest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime, timezone

from models.user import User, UserPreferences, AIVerbosity, ProposalStyle
from schemas.user_schema import (
    CreateUserRequest,
    UpdatePreferencesRequest,
    UpdateUserRequest,
)
from services.user_service import UserService


class TestUserServiceGetProfile(unittest.IsolatedAsyncioTestCase):
    @patch("services.user_service.user_repository")
    async def test_get_profile_delegates_to_repository(self, mock_repo):
        expected = User(user_id="u1", username="test")
        mock_repo.get_by_id = AsyncMock(return_value=expected)
        result = await UserService.get_profile("u1")
        self.assertEqual(result.user_id, "u1")
        mock_repo.get_by_id.assert_called_once_with("u1")


class TestUserServiceCreateProfile(unittest.IsolatedAsyncioTestCase):
    @patch("services.user_service.user_repository")
    async def test_create_generates_username(self, mock_repo):
        req = CreateUserRequest(user_id="abc12345-rest")
        mock_repo.create = AsyncMock(side_effect=lambda u: u)
        result = await UserService.create_profile(req)
        self.assertEqual(result.user_id, "abc12345-rest")
        # Auto-generated username from user_id prefix
        self.assertEqual(result.username, "user_abc12345")

    @patch("services.user_service.user_repository")
    async def test_create_uses_provided_username(self, mock_repo):
        req = CreateUserRequest(user_id="xyz", username="alice")
        mock_repo.create = AsyncMock(side_effect=lambda u: u)
        result = await UserService.create_profile(req)
        self.assertEqual(result.username, "alice")


class TestUserServiceUpdatePreferences(unittest.IsolatedAsyncioTestCase):
    @patch("services.user_service.user_repository")
    async def test_merges_partial_preferences(self, mock_repo):
        existing = User(
            user_id="u1",
            preferences=UserPreferences(
                ai_verbosity=AIVerbosity.MEDIUM,
                proposal_style=ProposalStyle.AUTO,
            ),
        )
        updated = User(
            user_id="u1",
            preferences=UserPreferences(
                ai_verbosity=AIVerbosity.HIGH,
                proposal_style=ProposalStyle.AUTO,
            ),
        )
        mock_repo.get_by_id = AsyncMock(return_value=existing)
        mock_repo.update_preferences = AsyncMock(return_value=updated)

        req = UpdatePreferencesRequest(ai_verbosity=AIVerbosity.HIGH)
        result = await UserService.update_preferences("u1", req)

        self.assertEqual(result.preferences.ai_verbosity, AIVerbosity.HIGH)
        # Unchanged field preserved
        self.assertEqual(result.preferences.proposal_style, ProposalStyle.AUTO)

    @patch("services.user_service.user_repository")
    async def test_returns_none_when_user_missing(self, mock_repo):
        mock_repo.get_by_id = AsyncMock(return_value=None)
        req = UpdatePreferencesRequest(ai_verbosity=AIVerbosity.LOW)
        result = await UserService.update_preferences("ghost", req)
        self.assertIsNone(result)


class TestUserServiceDeleteProfile(unittest.IsolatedAsyncioTestCase):
    @patch("services.user_service.user_repository")
    async def test_delete_delegates_to_soft_delete(self, mock_repo):
        mock_repo.soft_delete = AsyncMock(return_value=True)
        result = await UserService.delete_profile("u1")
        self.assertTrue(result)
        mock_repo.soft_delete.assert_called_once_with("u1")


if __name__ == "__main__":
    unittest.main()
