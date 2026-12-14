"""
User API Schemas — Request/response models for the user profile endpoints.

These are thin wrappers that decouple the public API shape from the internal
domain model, allowing either to evolve independently.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from models.user import (
    AIVerbosity,
    DefaultView,
    NotificationSettings,
    PrivacyMode,
    ProposalStyle,
    ThemeMode,
    UserPreferences,
)


# ─── Response ────────────────────────────────────────────────────────────────


class UserPreferencesResponse(BaseModel):
    """Serialised preferences as returned by the API."""

    ai_verbosity: AIVerbosity
    proposal_style: ProposalStyle
    default_view: DefaultView
    privacy_mode: PrivacyMode
    notification_settings: NotificationSettings
    theme: ThemeMode


class UserProfileResponse(BaseModel):
    """Full user profile as returned by GET /user/profile."""

    user_id: str
    username: str
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    timezone: Optional[str] = None
    locale: Optional[str] = None
    bio: Optional[str] = None
    preferences: UserPreferencesResponse
    created_at: datetime
    last_active_at: datetime


# ─── Requests ────────────────────────────────────────────────────────────────


class CreateUserRequest(BaseModel):
    """Body for POST /user/profile."""

    user_id: str = Field(..., description="Device-generated UUID")
    username: Optional[str] = None
    display_name: Optional[str] = None
    timezone: Optional[str] = None
    locale: Optional[str] = None
    bio: Optional[str] = None


class UpdateUserRequest(BaseModel):
    """Body for PUT /user/profile."""

    username: Optional[str] = None
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    timezone: Optional[str] = None
    locale: Optional[str] = None
    bio: Optional[str] = None


class UpdatePreferencesRequest(BaseModel):
    """Body for PATCH /user/preferences.  All fields optional for partial update."""

    ai_verbosity: Optional[AIVerbosity] = None
    proposal_style: Optional[ProposalStyle] = None
    default_view: Optional[DefaultView] = None
    privacy_mode: Optional[PrivacyMode] = None
    notification_settings: Optional[NotificationSettings] = None
    theme: Optional[ThemeMode] = None
