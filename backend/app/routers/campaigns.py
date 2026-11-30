from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, List, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from pydantic import BaseModel

from app.database import get_db
from app.dependencies import get_current_active_user
from app.models.campaign import Campaign, CampaignLead, CampaignLeadStatus, CampaignStatus
from app.models.customer import Lead
from app.models.organization import User

log = structlog.get_logger()

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


class CampaignCreate(BaseModel):
    name: str
    description: Optional[str] = None
    script: str
    qualification_questions: Optional[List[str]] = None
    max_calls_per_day: int = 100
    calling_start_hour: int = 9
    calling_end_hour: int = 18
    retry_count: int = 2
    timezone: str = "UTC"


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    script: Optional[str] = None
    qualification_questions: Optional[List[str]] = None
    max_calls_per_day: Optional[int] = None
    calling_start_hour: Optional[int] = None
    calling_end_hour: Optional[int] = None
    retry_count: Optional[int] = None
    timezone: Optional[str] = None


class CampaignAddLeads(BaseModel):
    lead_ids: List[uuid.UUID]


class CampaignResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    description: Optional[str] = None
    status: str
    script: str
    qualification_questions: Optional[List] = None
    max_calls_per_day: int
    calling_start_hour: int
    calling_end_hour: int
    retry_count: int
    timezone: str
    total_leads: int = 0
    leads_called: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CampaignListResponse(BaseModel):
    items: List[CampaignResponse]
    total: int
    page: int
    per_page: int


async def _campaign_response(db: AsyncSession, campaign: Campaign) -> CampaignResponse:
    total_res = await db.execute(select(func.count(CampaignLead.id)).where(CampaignLead.campaign_id == campaign.id))
    total_leads = total_res.scalar_one() or 0
    called_res = await db.execute(
        select(func.count(CampaignLead.id)).where(
            CampaignLead.campaign_id == campaign.id,
            CampaignLead.status.in_([CampaignLeadStatus.called, CampaignLeadStatus.completed]),
        )
    )
    leads_called = called_res.scalar_one() or 0
    return CampaignResponse(
        id=campaign.id, organization_id=campaign.organization_id,
        name=campaign.name, description=campaign.description,
        status=campaign.status.value, script=campaign.script,
        qualification_questions=campaign.qualification_questions,
        max_calls_per_day=campaign.max_calls_per_day,
        calling_start_hour=campaign.calling_start_hour,
        calling_end_hour=campaign.calling_end_hour,
        retry_count=campaign.retry_count, timezone=campaign.timezone,
        total_leads=total_leads, leads_called=leads_called,
        created_at=campaign.created_at, updated_at=campaign.updated_at,
    )


@router.get("", response_model=CampaignListResponse)
async def list_campaigns(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    total_res = await db.execute(
        select(func.count(Campaign.id)).where(Campaign.organization_id == current_user.organization_id)
    )
    total = total_res.scalar_one()
    result = await db.execute(
        select(Campaign)
        .where(Campaign.organization_id == current_user.organization_id)
        .order_by(Campaign.created_at.desc())
        .offset((page - 1) * per_page).limit(per_page)
    )
    campaigns = result.scalars().all()
    items = [await _campaign_response(db, c) for c in campaigns]
    return CampaignListResponse(items=items, total=total, page=page, per_page=per_page)


@router.post("", response_model=CampaignResponse, status_code=201)
async def create_campaign(
    body: CampaignCreate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    campaign = Campaign(
        organization_id=current_user.organization_id,
        name=body.name,
        description=body.description,
        script=body.script,
        qualification_questions=body.qualification_questions or [],
        max_calls_per_day=body.max_calls_per_day,
        calling_start_hour=body.calling_start_hour,
        calling_end_hour=body.calling_end_hour,
        retry_count=body.retry_count,
        timezone=body.timezone,
        status=CampaignStatus.draft,
    )
    db.add(campaign)
    await db.commit()
    await db.refresh(campaign)
    return await _campaign_response(db, campaign)


@router.get("/{campaign_id}", response_model=CampaignResponse)
async def get_campaign(
    campaign_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.organization_id == current_user.organization_id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return await _campaign_response(db, campaign)


@router.put("/{campaign_id}", response_model=CampaignResponse)
async def update_campaign(
    campaign_id: uuid.UUID,
    body: CampaignUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.organization_id == current_user.organization_id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(campaign, field, value)
    await db.commit()
    await db.refresh(campaign)
    return await _campaign_response(db, campaign)


@router.post("/{campaign_id}/start", response_model=CampaignResponse)
async def start_campaign(
    campaign_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.organization_id == current_user.organization_id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status not in (CampaignStatus.draft, CampaignStatus.paused):
        raise HTTPException(status_code=400, detail=f"Campaign cannot be started from status '{campaign.status.value}'")
    campaign.status = CampaignStatus.active
    await db.commit()
    await db.refresh(campaign)
    return await _campaign_response(db, campaign)


@router.post("/{campaign_id}/pause", response_model=CampaignResponse)
async def pause_campaign(
    campaign_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.organization_id == current_user.organization_id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status != CampaignStatus.active:
        raise HTTPException(status_code=400, detail="Only active campaigns can be paused")
    campaign.status = CampaignStatus.paused
    await db.commit()
    await db.refresh(campaign)
    return await _campaign_response(db, campaign)


@router.post("/{campaign_id}/complete", response_model=CampaignResponse)
async def complete_campaign(
    campaign_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.organization_id == current_user.organization_id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    campaign.status = CampaignStatus.completed
    await db.commit()
    await db.refresh(campaign)
    return await _campaign_response(db, campaign)


@router.post("/{campaign_id}/leads")
async def add_leads_to_campaign(
    campaign_id: uuid.UUID,
    body: CampaignAddLeads,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.organization_id == current_user.organization_id)
    )
    campaign = result.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    added = 0
    for lead_id in body.lead_ids:
        # Check lead belongs to org
        lead_res = await db.execute(
            select(Lead).where(Lead.id == lead_id, Lead.organization_id == current_user.organization_id)
        )
        if not lead_res.scalar_one_or_none():
            continue
        # Check not already added
        existing = await db.execute(
            select(CampaignLead).where(CampaignLead.campaign_id == campaign_id, CampaignLead.lead_id == lead_id)
        )
        if existing.scalar_one_or_none():
            continue
        db.add(CampaignLead(campaign_id=campaign_id, lead_id=lead_id, status=CampaignLeadStatus.pending))
        added += 1

    await db.commit()
    return {"added": added, "total_requested": len(body.lead_ids)}
