"""
User Repository — Neo4j persistence for User nodes.

All database interaction for the User entity is encapsulated here.
The repository speaks Cypher and returns domain ``User`` instances.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from db.neo4j_client import db_client
from models.user import User, UserPreferences
from utils.log import Log


class UserRepository:
    """CRUD operations on Neo4j ``(:User)`` nodes."""

    # ── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _serialize_preferences(prefs: UserPreferences) -> str:
        """Encode preferences as a JSON string for storage."""
        return prefs.model_dump_json()

    @staticmethod
    def _deserialize_preferences(raw: Optional[str]) -> UserPreferences:
        """Decode a JSON string back into UserPreferences."""
        if not raw:
            return UserPreferences()
        try:
            return UserPreferences.model_validate_json(raw)
        except Exception:
            Log.warn("Failed to parse stored preferences — using defaults")
            return UserPreferences()

    @staticmethod
    def _to_python_datetime(value) -> datetime:
        """Convert a Neo4j DateTime (or string) to a Python datetime."""
        if isinstance(value, datetime):
            return value
        # Neo4j driver DateTime has .to_native()
        if hasattr(value, "to_native"):
            return value.to_native()
        # String fallback (ISO format)
        if isinstance(value, str):
            try:
                return datetime.fromisoformat(value)
            except (ValueError, TypeError):
                pass
        # Neo4j DateTime also supports iso_format()
        if hasattr(value, "iso_format"):
            try:
                return datetime.fromisoformat(value.iso_format())
            except (ValueError, TypeError):
                pass
        return datetime.now(timezone.utc)

    @staticmethod
    def _row_to_user(props: Dict[str, Any]) -> User:
        """Map a Neo4j property map to a ``User`` domain model."""
        prefs = UserRepository._deserialize_preferences(
            props.get("preferences_json")
        )
        return User(
            user_id=props.get("user_id", ""),
            username=props.get("username", "nexus_user"),
            display_name=props.get("display_name"),
            avatar_url=props.get("avatar_url"),
            timezone=props.get("timezone"),
            locale=props.get("locale"),
            bio=props.get("bio"),
            preferences=prefs,
            created_at=UserRepository._to_python_datetime(
                props.get("created_at", datetime.now(timezone.utc))
            ),
            last_active_at=UserRepository._to_python_datetime(
                props.get("last_active_at", datetime.now(timezone.utc))
            ),
            is_deleted=bool(props.get("is_deleted", False)),
        )

    # ── Read ─────────────────────────────────────────────────────────────

    @staticmethod
    async def get_by_id(user_id: str) -> Optional[User]:
        """Fetch a single user by their UUID.  Returns ``None`` if not found."""
        cypher = """
            MATCH (u:User {user_id: $user_id})
            WHERE u.is_deleted = false OR u.is_deleted IS NULL
            RETURN properties(u) AS props
            LIMIT 1
        """
        try:
            results = await db_client.execute_read(cypher, {"user_id": user_id})
            if not results:
                return None
            return UserRepository._row_to_user(results[0]["props"])
        except Exception as e:
            Log.error(f"UserRepository.get_by_id failed: {e}")
            return None

    # ── Create ───────────────────────────────────────────────────────────

    @staticmethod
    async def create(user: User) -> User:
        """Persist a new User node and return the saved instance.

        Uses MERGE to be idempotent — safe to call multiple times
        with the same user_id without triggering ConstraintErrors.
        """
        cypher = """
            MERGE (u:User {user_id: $user_id})
            ON CREATE SET
                u.username        = $username,
                u.display_name    = $display_name,
                u.avatar_url      = $avatar_url,
                u.timezone        = $timezone,
                u.locale          = $locale,
                u.bio             = $bio,
                u.preferences_json = $preferences_json,
                u.created_at      = datetime($created_at),
                u.last_active_at  = datetime($last_active_at),
                u.is_deleted      = false
            RETURN properties(u) AS props
        """
        params = {
            "user_id": user.user_id,
            "username": user.username,
            "display_name": user.display_name,
            "avatar_url": user.avatar_url,
            "timezone": user.timezone,
            "locale": user.locale,
            "bio": user.bio,
            "preferences_json": UserRepository._serialize_preferences(
                user.preferences
            ),
            "created_at": user.created_at.isoformat(),
            "last_active_at": user.last_active_at.isoformat(),
        }
        try:
            results = await db_client.execute_write(cypher, params)
            if results:
                return UserRepository._row_to_user(results[0]["props"])
            return user
        except Exception as e:
            Log.error(f"UserRepository.create failed: {e}")
            raise

    # ── Update ───────────────────────────────────────────────────────────

    @staticmethod
    async def update(user_id: str, updates: Dict[str, Any]) -> Optional[User]:
        """Apply a partial update to an existing User node.

        ``updates`` should be a flat dict of property names to new values.
        Preferences must be pre-serialised as ``preferences_json``.
        """
        if not updates:
            return await UserRepository.get_by_id(user_id)

        # Always touch last_active_at
        updates["last_active_at"] = datetime.now(timezone.utc).isoformat()

        set_clauses = ", ".join(f"u.{key} = ${key}" for key in updates)
        cypher = f"""
            MATCH (u:User {{user_id: $user_id}})
            SET {set_clauses}
            RETURN properties(u) AS props
        """
        params = {"user_id": user_id, **updates}
        try:
            results = await db_client.execute_write(cypher, params)
            if not results:
                return None
            return UserRepository._row_to_user(results[0]["props"])
        except Exception as e:
            Log.error(f"UserRepository.update failed: {e}")
            return None

    # ── Update Preferences ───────────────────────────────────────────────

    @staticmethod
    async def update_preferences(
        user_id: str, prefs: UserPreferences
    ) -> Optional[User]:
        """Overwrite the preferences JSON blob for a user."""
        return await UserRepository.update(
            user_id,
            {"preferences_json": UserRepository._serialize_preferences(prefs)},
        )

    # ── Soft-delete ──────────────────────────────────────────────────────

    @staticmethod
    async def soft_delete(user_id: str) -> bool:
        """Mark a user as deleted without removing the node."""
        cypher = """
            MATCH (u:User {user_id: $user_id})
            SET u.is_deleted = true,
                u.last_active_at = datetime($now)
            RETURN u.user_id AS uid
        """
        params = {
            "user_id": user_id,
            "now": datetime.now(timezone.utc).isoformat(),
        }
        try:
            results = await db_client.execute_write(cypher, params)
            return bool(results)
        except Exception as e:
            Log.error(f"UserRepository.soft_delete failed: {e}")
            return False

    # ── Get-or-create (bootstrap) ────────────────────────────────────────

    @staticmethod
    async def get_or_create(user_id: str) -> User:
        """Return existing user or create a default one.

        This is the main entry-point for the auto-bootstrap flow:
        the mobile app sends a device UUID on first launch and the
        backend ensures a profile exists.
        """
        existing = await UserRepository.get_by_id(user_id)
        if existing:
            # Touch last_active_at
            await UserRepository.update(
                user_id,
                {"last_active_at": datetime.now(timezone.utc).isoformat()},
            )
            return existing

        new_user = User(user_id=user_id)
        return await UserRepository.create(new_user)


user_repository = UserRepository()
