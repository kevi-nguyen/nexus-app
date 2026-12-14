"""
User Profile Domain Models.

Defines the canonical User and UserPreferences models used across the
entire Nexus backend — services, repositories, LangGraph pipeline, and API.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ─── Preference Enums ────────────────────────────────────────────────────────


class AIVerbosity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ProposalStyle(str, Enum):
    AUTO = "auto"
    SUGGEST = "suggest"
    ASK_HEAVY = "ask-heavy"


class DefaultView(str, Enum):
    ORBIT = "orbit"
    LIST = "list"


class PrivacyMode(str, Enum):
    LOCAL = "local"
    CLOUD = "cloud"
    HYBRID = "hybrid"


class ThemeMode(str, Enum):
    LIGHT = "light"
    DARK = "dark"
    SYSTEM = "system"


# ─── UserPreferences ─────────────────────────────────────────────────────────


class NotificationSettings(BaseModel):
    """Granular notification preferences."""

    enabled: bool = True
    pulse_reminders: bool = True
    engine_decay_alerts: bool = True
    proposal_notifications: bool = True


class UserPreferences(BaseModel):
    """User-level configuration that tunes AI behavior and UI defaults.

    Every field has a sensible default so that a newly created user
    requires zero configuration.
    """

    ai_verbosity: AIVerbosity = AIVerbosity.MEDIUM
    proposal_style: ProposalStyle = ProposalStyle.AUTO
    default_view: DefaultView = DefaultView.ORBIT
    privacy_mode: PrivacyMode = PrivacyMode.LOCAL
    notification_settings: NotificationSettings = Field(
        default_factory=NotificationSettings,
    )
    theme: ThemeMode = ThemeMode.DARK


# ─── User ─────────────────────────────────────────────────────────────────────


class User(BaseModel):
    """Core user identity model.

    Designed for single-user today, multi-user tomorrow.  The ``user_id``
    is a device-generated UUID stored in AsyncStorage on the mobile client
    and sent as the ``X-User-ID`` header on every request.
    """

    user_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Device-generated UUID, primary key.",
    )
    username: str = Field(
        default="nexus_user",
        min_length=1,
        max_length=64,
        description="Unique handle (auto-generated for bootstrapped users).",
    )

    # Optional profile
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    timezone: Optional[str] = None
    locale: Optional[str] = None
    bio: Optional[str] = None

    # Preferences (nested)
    preferences: UserPreferences = Field(default_factory=UserPreferences)

    # Timestamps
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )
    last_active_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    # Soft-delete flag
    is_deleted: bool = False
