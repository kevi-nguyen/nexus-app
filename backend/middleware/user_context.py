"""
User Context Middleware — lightweight identity injection.

Provides FastAPI dependencies for extracting the user identity from
the ``X-User-ID`` request header.  No OAuth; just device-generated UUIDs.
"""
from __future__ import annotations

from typing import Optional

from fastapi import Header, HTTPException


async def get_user_id(
    x_user_id: str = Header(..., alias="X-User-ID"),
) -> str:
    """Require an ``X-User-ID`` header.  Returns the raw string.

    Raises ``401`` when the header is missing or empty.
    """
    if not x_user_id or not x_user_id.strip():
        raise HTTPException(
            status_code=401,
            detail="X-User-ID header is required.",
        )
    return x_user_id.strip()


async def get_optional_user_id(
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
) -> Optional[str]:
    """Optionally extract ``X-User-ID``.

    Returns ``None`` when the header is absent — useful for endpoints
    that work with or without authentication (e.g. health checks).
    """
    if x_user_id and x_user_id.strip():
        return x_user_id.strip()
    return None
