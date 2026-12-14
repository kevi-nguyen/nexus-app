"""
User Service — business logic for user profile management.

Orchestrates validation, default-application, and repository delegation.
No direct DB access; all persistence goes through ``UserRepository``.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from models.user import User, UserPreferences
from repositories.user_repository import user_repository
from schemas.user_schema import (
    CreateUserRequest,
    UpdatePreferencesRequest,
    UpdateUserRequest,
)
from utils.log import Log


class UserService:
    """High-level operations on user profiles."""

    # ── Read ─────────────────────────────────────────────────────────────

    @staticmethod
    async def get_profile(user_id: str) -> Optional[User]:
        """Return a user profile or ``None`` if not found."""
        return await user_repository.get_by_id(user_id)

    # ── Create ───────────────────────────────────────────────────────────

    @staticmethod
    async def create_profile(req: CreateUserRequest) -> User:
        """Create a new user profile from an API request."""
        user = User(
            user_id=req.user_id,
            username=req.username or f"user_{req.user_id[:8]}",
            display_name=req.display_name,
            timezone=req.timezone,
            locale=req.locale,
            bio=req.bio,
        )
        Log.info(f"Creating user profile: {user.user_id}")
        return await user_repository.create(user)

    # ── Update ───────────────────────────────────────────────────────────

    @staticmethod
    async def update_profile(
        user_id: str, req: UpdateUserRequest
    ) -> Optional[User]:
        """Apply a partial profile update."""
        updates: Dict[str, Any] = {}
        for field in ("username", "display_name", "avatar_url", "timezone", "locale", "bio"):
            value = getattr(req, field, None)
            if value is not None:
                updates[field] = value

        if not updates:
            return await user_repository.get_by_id(user_id)

        Log.info(f"Updating user profile {user_id}: {list(updates.keys())}")
        return await user_repository.update(user_id, updates)

    # ── Preferences ──────────────────────────────────────────────────────

    @staticmethod
    async def update_preferences(
        user_id: str, req: UpdatePreferencesRequest
    ) -> Optional[User]:
        """Merge partial preference updates into the existing preferences."""
        existing = await user_repository.get_by_id(user_id)
        if not existing:
            return None

        # Merge: only overwrite fields that were explicitly provided
        current = existing.preferences.model_dump()
        patch = req.model_dump(exclude_none=True)
        merged = {**current, **patch}

        new_prefs = UserPreferences(**merged)
        Log.info(f"Updating preferences for {user_id}: {list(patch.keys())}")
        return await user_repository.update_preferences(user_id, new_prefs)

    # ── Delete ───────────────────────────────────────────────────────────

    @staticmethod
    async def delete_profile(user_id: str) -> bool:
        """Soft-delete a user profile."""
        Log.info(f"Soft-deleting user profile: {user_id}")
        return await user_repository.soft_delete(user_id)

    # ── Bootstrap ────────────────────────────────────────────────────────

    @staticmethod
    async def get_or_create_profile(user_id: str) -> User:
        """Ensure a profile exists for the given user_id.

        Used by the middleware/chat pipeline to guarantee a user
        context without requiring explicit registration.
        """
        return await user_repository.get_or_create(user_id)


user_service = UserService()
