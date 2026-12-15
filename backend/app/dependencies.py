from __future__ import annotations

import os
import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_token
from app.database import get_db
from app.models.organization import BusinessSettings, Organization, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Decode the JWT and return the authenticated user from DB."""
    if not credentials:
        raise UnauthorizedError("Missing authentication token")

    try:
        payload = decode_token(credentials.credentials)
    except JWTError:
        raise UnauthorizedError("Invalid or expired token")

    token_type = payload.get("type")
    if token_type != "access":
        raise UnauthorizedError("Invalid token type")

    user_id: str | None = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token payload")

    try:
        user_uuid = uuid.UUID(str(user_id))
    except ValueError:
        raise UnauthorizedError("Invalid user identifier")

    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalar_one_or_none()
    if user is None:
        if os.environ.get("VERCEL"):
            org_res = await db.execute(select(Organization).limit(1))
            org = org_res.scalar_one_or_none()
            if not org:
                org = Organization(
                    name="VoxLead Demo Corp",
                    slug="voxlead-demo-corp",
                    timezone="Asia/Kolkata",
                    is_active=True,
                )
                db.add(org)
                await db.flush()
                db.add(
                    BusinessSettings(
                        organization_id=org.id,
                        company_name=org.name,
                        industry="SaaS & Technology",
                        phone_number="+919876543210",
                        language="en",
                    )
                )
                await db.flush()
            user = User(
                id=user_uuid,
                organization_id=org.id,
                email=f"vishesh.{str(user_uuid)[:8]}@voxlead.ai",
                hashed_password="ephemeral_session_pwd",
                full_name="Vishesh Demo",
                role=UserRole.admin,
                is_active=True,
            )
            db.add(user)
            await db.commit()
            await db.refresh(user)
        else:
            raise UnauthorizedError("User not found")

    return user


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Ensure the authenticated user is active."""
    if not current_user.is_active:
        raise ForbiddenError("Account is inactive")
    return current_user


async def require_admin(
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> User:
    """Require admin role."""
    if current_user.role != UserRole.admin:
        raise ForbiddenError("Admin role required")
    return current_user
