from __future__ import annotations

from typing import Annotated, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.core.security import hash_password
from app.database import get_db
from app.dependencies import get_current_active_user, require_admin
from app.models.organization import BusinessSettings, Organization, User, UserRole
from app.schemas.auth import (
    BusinessSettingsResponse,
    BusinessSettingsUpdate,
    OrganizationResponse,
    UserCreate,
    UserResponse,
)
from pydantic import BaseModel

log = structlog.get_logger()

router = APIRouter(prefix="/settings", tags=["settings"])


class OrgUpdate(BaseModel):
    name: Optional[str] = None
    timezone: Optional[str] = None


# ── Business Settings ────────────────────────────────────────────────────────

@router.get("/business", response_model=BusinessSettingsResponse)
async def get_business_settings(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(BusinessSettings).where(BusinessSettings.organization_id == current_user.organization_id)
    )
    settings_obj = result.scalar_one_or_none()
    if not settings_obj:
        raise HTTPException(status_code=404, detail="Business settings not found")
    return BusinessSettingsResponse.model_validate(settings_obj)


@router.put("/business", response_model=BusinessSettingsResponse)
async def update_business_settings(
    body: BusinessSettingsUpdate,
    current_user: Annotated[User, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(BusinessSettings).where(BusinessSettings.organization_id == current_user.organization_id)
    )
    settings_obj = result.scalar_one_or_none()
    if not settings_obj:
        raise HTTPException(status_code=404, detail="Business settings not found")

    for field, value in body.model_dump(exclude_none=True).items():
        setattr(settings_obj, field, value)
    await db.commit()
    await db.refresh(settings_obj)
    return BusinessSettingsResponse.model_validate(settings_obj)


# ── Organization ─────────────────────────────────────────────────────────────

@router.get("/organization", response_model=OrganizationResponse)
async def get_organization(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Organization).where(Organization.id == current_user.organization_id))
    org = result.scalar_one()
    return OrganizationResponse.model_validate(org)


@router.put("/organization", response_model=OrganizationResponse)
async def update_organization(
    body: OrgUpdate,
    current_user: Annotated[User, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Organization).where(Organization.id == current_user.organization_id))
    org = result.scalar_one()
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(org, field, value)
    await db.commit()
    await db.refresh(org)
    return OrganizationResponse.model_validate(org)


# ── User Management ──────────────────────────────────────────────────────────

@router.get("/users", response_model=list[UserResponse])
async def list_users(
    current_user: Annotated[User, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
    page: int = 1,
    per_page: int = 20,
):
    offset = (page - 1) * per_page
    result = await db.execute(
        select(User)
        .where(User.organization_id == current_user.organization_id)
        .offset(offset)
        .limit(per_page)
    )
    users = result.scalars().all()
    return [UserResponse.model_validate(u) for u in users]


@router.post("/users/invite", response_model=UserResponse, status_code=201)
async def invite_user(
    body: UserCreate,
    current_user: Annotated[User, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    from app.services.auth_service import get_user_by_email
    existing = await get_user_by_email(db, body.email)
    if existing:
        raise HTTPException(status_code=409, detail="Email already in use")

    new_user = User(
        organization_id=current_user.organization_id,
        email=body.email.lower(),
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role=UserRole(body.role),
        is_active=True,
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return UserResponse.model_validate(new_user)


@router.delete("/users/{user_id}", status_code=204)
async def deactivate_user(
    user_id: str,
    current_user: Annotated[User, Depends(require_admin)],
    db: AsyncSession = Depends(get_db),
):
    if str(current_user.id) == user_id:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own account")
    result = await db.execute(
        select(User).where(User.id == user_id, User.organization_id == current_user.organization_id)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    await db.commit()
