from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Optional

import structlog
from slugify import slugify
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, create_refresh_token, hash_password, verify_password, decode_token
from app.models.organization import BusinessSettings, Organization, User, UserRole
from jose import JWTError

log = structlog.get_logger()


async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
    result = await db.execute(select(User).where(User.email == email.lower()))
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID, org_id: uuid.UUID) -> Optional[User]:
    result = await db.execute(
        select(User).where(User.id == user_id, User.organization_id == org_id)
    )
    return result.scalar_one_or_none()


def _make_tokens(user: User) -> dict:
    data = {"sub": str(user.id), "org_id": str(user.organization_id), "role": user.role.value}
    return {
        "access_token": create_access_token(data),
        "refresh_token": create_refresh_token(data),
        "token_type": "bearer",
    }


async def register_user(
    db: AsyncSession,
    org_name: str,
    email: str,
    password: str,
    full_name: str,
) -> tuple[Organization, User, dict]:
    email = email.lower()
    existing = await get_user_by_email(db, email)
    if existing:
        raise ConflictError("An account with this email already exists")

    # Generate unique slug
    base_slug = slugify(org_name)
    slug = base_slug
    counter = 1
    while True:
        result = await db.execute(select(Organization).where(Organization.slug == slug))
        if not result.scalar_one_or_none():
            break
        slug = f"{base_slug}-{counter}"
        counter += 1

    org = Organization(name=org_name, slug=slug)
    db.add(org)
    await db.flush()

    user = User(
        organization_id=org.id,
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role=UserRole.admin,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    settings_obj = BusinessSettings(
        organization_id=org.id,
        company_name=org_name,
        language="en",
    )
    db.add(settings_obj)
    await db.commit()
    await db.refresh(org)
    await db.refresh(user)

    log.info("user_registered", user_id=str(user.id), org_id=str(org.id))
    return org, user, _make_tokens(user)


async def login_user(db: AsyncSession, email: str, password: str) -> tuple[User, dict]:
    user = await get_user_by_email(db, email.lower())
    if not user or not verify_password(password, user.hashed_password):
        raise UnauthorizedError("Invalid email or password")
    if not user.is_active:
        raise UnauthorizedError("Account is inactive")

    log.info("user_login", user_id=str(user.id))
    return user, _make_tokens(user)


async def refresh_tokens(db: AsyncSession, refresh_token: str) -> dict:
    try:
        payload = decode_token(refresh_token)
    except JWTError:
        raise UnauthorizedError("Invalid or expired refresh token")

    if payload.get("type") != "refresh":
        raise UnauthorizedError("Invalid token type")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token payload")

    result = await db.execute(select(User).where(User.id == user_id, User.is_active == True))
    user = result.scalar_one_or_none()
    if not user:
        raise UnauthorizedError("User not found or inactive")

    data = {"sub": str(user.id), "org_id": str(user.organization_id), "role": user.role.value}
    return {
        "access_token": create_access_token(data),
        "token_type": "bearer",
    }


async def update_user(db: AsyncSession, user: User, **kwargs) -> User:
    for key, value in kwargs.items():
        if value is not None:
            setattr(user, key, value)
    await db.commit()
    await db.refresh(user)
    return user


async def change_password(db: AsyncSession, user: User, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.hashed_password):
        raise UnauthorizedError("Current password is incorrect")
    user.hashed_password = hash_password(new_password)
    await db.commit()
