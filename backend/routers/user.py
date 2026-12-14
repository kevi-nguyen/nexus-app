"""User profile endpoints — CRUD + preferences management."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from middleware.user_context import get_user_id
from schemas.user_schema import (
    CreateUserRequest,
    UpdatePreferencesRequest,
    UpdateUserRequest,
    UserProfileResponse,
)
from services.user_service import user_service

router = APIRouter(prefix="/user", tags=["user"])


# ─── Helpers ─────────────────────────────────────────────────────────────────


def _to_response(user) -> UserProfileResponse:
    """Map a domain ``User`` to the API response schema."""
    return UserProfileResponse(
        user_id=user.user_id,
        username=user.username,
        display_name=user.display_name,
        avatar_url=user.avatar_url,
        timezone=user.timezone,
        locale=user.locale,
        bio=user.bio,
        preferences=user.preferences.model_dump(),
        created_at=user.created_at,
        last_active_at=user.last_active_at,
    )


# ─── Endpoints ───────────────────────────────────────────────────────────────


@router.get("/profile", response_model=UserProfileResponse)
async def get_profile(user_id: str = Depends(get_user_id)):
    """Fetch the current user's profile."""
    user = await user_service.get_profile(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    return _to_response(user)


@router.post("/profile", response_model=UserProfileResponse, status_code=201)
async def create_profile(req: CreateUserRequest):
    """Create a new user profile (called once on device bootstrap)."""
    existing = await user_service.get_profile(req.user_id)
    if existing:
        # Idempotent: return existing profile instead of 409
        return _to_response(existing)

    user = await user_service.create_profile(req)
    return _to_response(user)


@router.put("/profile", response_model=UserProfileResponse)
async def update_profile(
    req: UpdateUserRequest,
    user_id: str = Depends(get_user_id),
):
    """Full profile update."""
    user = await user_service.update_profile(user_id, req)
    if not user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    return _to_response(user)


@router.patch("/preferences", response_model=UserProfileResponse)
async def update_preferences(
    req: UpdatePreferencesRequest,
    user_id: str = Depends(get_user_id),
):
    """Partial preferences update."""
    user = await user_service.update_preferences(user_id, req)
    if not user:
        raise HTTPException(status_code=404, detail="User profile not found.")
    return _to_response(user)


@router.delete("/profile", status_code=200)
async def delete_profile(user_id: str = Depends(get_user_id)):
    """Soft-delete the user profile."""
    success = await user_service.delete_profile(user_id)
    if not success:
        raise HTTPException(status_code=404, detail="User profile not found.")
    return {"detail": "Profile deleted."}
