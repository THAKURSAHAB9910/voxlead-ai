from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta
from typing import Annotated, List, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.database import get_db
from app.dependencies import get_current_active_user
from app.models.followup import FollowUp, FollowUpPriority, FollowUpStatus
from app.models.organization import User

log = structlog.get_logger()

router = APIRouter(prefix="/followups", tags=["follow-ups"])


class FollowUpCreate(BaseModel):
    lead_id: uuid.UUID
    call_id: Optional[uuid.UUID] = None
    title: str
    description: Optional[str] = None
    due_date: datetime
    priority: FollowUpPriority = FollowUpPriority.medium
    callback_preference: Optional[str] = None


class FollowUpUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: Optional[FollowUpPriority] = None
    status: Optional[FollowUpStatus] = None
    callback_preference: Optional[str] = None


class FollowUpResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    lead_id: uuid.UUID
    call_id: Optional[uuid.UUID] = None
    title: str
    description: Optional[str] = None
    due_date: datetime
    priority: str
    status: str
    callback_preference: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FollowUpListResponse(BaseModel):
    items: List[FollowUpResponse]
    total: int
    page: int
    per_page: int


@router.get("", response_model=FollowUpListResponse)
async def list_followups(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    lead_id: Optional[uuid.UUID] = None,
    overdue_only: bool = False,
):
    query = select(FollowUp).where(FollowUp.organization_id == current_user.organization_id)
    if status:
        query = query.where(FollowUp.status == status)
    if lead_id:
        query = query.where(FollowUp.lead_id == lead_id)
    if overdue_only:
        query = query.where(FollowUp.due_date < datetime.now(timezone.utc), FollowUp.status == FollowUpStatus.pending)

    total_res = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_res.scalar_one()

    result = await db.execute(
        query.order_by(FollowUp.due_date.asc()).offset((page - 1) * per_page).limit(per_page)
    )
    items = result.scalars().all()
    return FollowUpListResponse(items=[FollowUpResponse.model_validate(f) for f in items], total=total, page=page, per_page=per_page)


@router.post("", response_model=FollowUpResponse, status_code=201)
async def create_followup(
    body: FollowUpCreate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    fu = FollowUp(
        organization_id=current_user.organization_id,
        lead_id=body.lead_id,
        call_id=body.call_id,
        title=body.title,
        description=body.description,
        due_date=body.due_date,
        priority=body.priority,
        callback_preference=body.callback_preference,
        status=FollowUpStatus.pending,
    )
    db.add(fu)
    await db.commit()
    await db.refresh(fu)
    return FollowUpResponse.model_validate(fu)


@router.get("/{followup_id}", response_model=FollowUpResponse)
async def get_followup(
    followup_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(FollowUp).where(FollowUp.id == followup_id, FollowUp.organization_id == current_user.organization_id)
    )
    fu = result.scalar_one_or_none()
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    return FollowUpResponse.model_validate(fu)


@router.put("/{followup_id}", response_model=FollowUpResponse)
async def update_followup(
    followup_id: uuid.UUID,
    body: FollowUpUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(FollowUp).where(FollowUp.id == followup_id, FollowUp.organization_id == current_user.organization_id)
    )
    fu = result.scalar_one_or_none()
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(fu, field, value)
    await db.commit()
    await db.refresh(fu)
    return FollowUpResponse.model_validate(fu)


@router.delete("/{followup_id}", status_code=204)
async def delete_followup(
    followup_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(FollowUp).where(FollowUp.id == followup_id, FollowUp.organization_id == current_user.organization_id)
    )
    fu = result.scalar_one_or_none()
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    await db.delete(fu)
    await db.commit()
