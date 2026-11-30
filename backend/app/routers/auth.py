from __future__ import annotations

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, UnauthorizedError
from app.database import get_db
from app.dependencies import get_current_active_user, require_admin
from app.models.organization import BusinessSettings, Organization, User, UserRole
from app.schemas.auth import (
    AccessTokenResponse,
    AuthResponse,
    BusinessSettingsResponse,
    BusinessSettingsUpdate,
    ChangePasswordRequest,
    LoginRequest,
    MeResponse,
    OrganizationResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
    UserUpdate,
)
from app.services import auth_service

log = structlog.get_logger()

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=201)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register a new organization and admin user."""
    try:
        org, user, tokens = await auth_service.register_user(
            db, body.organization_name, body.email, body.password, body.full_name
        )
    except ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return {**tokens, "user": UserResponse.model_validate(user)}


@router.post("/login", response_model=AuthResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate and return JWT tokens."""
    try:
        user, tokens = await auth_service.login_user(db, body.email, body.password)
    except UnauthorizedError as e:
        raise HTTPException(status_code=401, detail=str(e))
    return {**tokens, "user": UserResponse.model_validate(user)}


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh_token(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Get a new access token using a refresh token."""
    try:
        result = await auth_service.refresh_tokens(db, body.refresh_token)
    except UnauthorizedError as e:
        raise HTTPException(status_code=401, detail=str(e))
    return result


@router.get("/me", response_model=MeResponse)
async def get_me(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    """Return current authenticated user and organization."""
    result = await db.execute(select(Organization).where(Organization.id == current_user.organization_id))
    org = result.scalar_one()
    return {"user": UserResponse.model_validate(current_user), "organization": OrganizationResponse.model_validate(org)}


@router.put("/me", response_model=UserResponse)
async def update_me(
    body: UserUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    """Update current user profile."""
    if body.email and body.email.lower() != current_user.email:
        existing = await auth_service.get_user_by_email(db, body.email)
        if existing:
            raise HTTPException(status_code=409, detail="Email already in use")
    updates = body.model_dump(exclude_none=True)
    if "email" in updates:
        updates["email"] = updates["email"].lower()
    user = await auth_service.update_user(db, current_user, **updates)
    return UserResponse.model_validate(user)


@router.post("/change-password", status_code=204)
async def change_password(
    body: ChangePasswordRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    """Change the authenticated user's password."""
    try:
        await auth_service.change_password(db, current_user, body.current_password, body.new_password)
    except UnauthorizedError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/logout", status_code=200)
async def logout(current_user: Annotated[User, Depends(get_current_active_user)]):
    """Logout (client clears tokens)."""
    return {"message": "Logged out successfully"}
