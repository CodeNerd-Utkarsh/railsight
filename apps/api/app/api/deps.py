"""Request dependencies.

Phase 0 has no login: the UI picks a seeded mock user ("acting as") and sends its id in the
X-User-Id header. #14 replaces this with JWT/OIDC; endpoints keep depending on current_user.
"""

from uuid import UUID

from fastapi import Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models import AppUser


async def current_user(
    x_user_id: UUID | None = Header(None, description="Phase 0 stand-in for authentication"),
    session: AsyncSession = Depends(get_session),
) -> AppUser:
    if x_user_id is None:
        raise HTTPException(401, "X-User-Id header required (pick a user in the UI)")
    user = await session.get(AppUser, x_user_id)
    if user is None:
        raise HTTPException(401, "unknown user")
    return user
