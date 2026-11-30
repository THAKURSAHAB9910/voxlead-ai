from __future__ import annotations

import json
import uuid
from typing import Annotated, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_active_user
from app.models.call import Call, CallStatus, CallTranscript, CallSummary
from app.models.customer import Customer, Lead, LeadStatus
from app.models.followup import FollowUp, FollowUpPriority, FollowUpStatus
from app.models.organization import BusinessSettings, User
from app.models.webhook import WebhookEvent
from app.schemas.call import CallListResponse, CallResponse, OutboundCallRequest, TranscriptResponse, SummaryResponse
from app.services import webhook_service
from app.services.vapi_service import vapi_service
from app.utils.phone import is_valid_phone, normalize_phone
from datetime import datetime, timezone, timedelta

log = structlog.get_logger()

router = APIRouter(prefix="/calls", tags=["calls"])


@router.post("/outbound", response_model=CallResponse, status_code=201)
async def initiate_outbound_call(
    body: OutboundCallRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    """Initiate an AI-powered outbound call to a lead."""
    # Load lead
    lead_res = await db.execute(
        select(Lead).where(Lead.id == body.lead_id, Lead.organization_id == current_user.organization_id)
        .options(selectinload(Lead.customer))
    )
    lead = lead_res.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    # Pre-call validation
    if not lead.consent_given:
        raise HTTPException(status_code=400, detail="Cannot call lead without consent_given=True")
    if lead.opted_out:
        raise HTTPException(status_code=400, detail="Lead has opted out of calls")
    if lead.status in (LeadStatus.invalid, LeadStatus.not_interested):
        raise HTTPException(status_code=400, detail=f"Lead status '{lead.status.value}' is not callable")

    customer = lead.customer
    if not customer:
        raise HTTPException(status_code=400, detail="Lead has no associated customer")
    if not customer.phone:
        raise HTTPException(status_code=400, detail="Customer has no phone number")

    try:
        phone_e164 = normalize_phone(customer.phone)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid phone number: {customer.phone}")

    # Load business settings
    settings_res = await db.execute(
        select(BusinessSettings).where(BusinessSettings.organization_id == current_user.organization_id)
    )
    business_settings = settings_res.scalar_one_or_none()
    if not business_settings:
        raise HTTPException(status_code=400, detail="Business settings not configured")

    # Load campaign if provided
    campaign = None
    if body.campaign_id:
        camp_res = await db.execute(
            select(Campaign).where(Campaign.id == body.campaign_id, Campaign.organization_id == current_user.organization_id)
        )
        campaign = camp_res.scalar_one_or_none()

    # Initiate via Vapi
    try:
        vapi_response = await vapi_service.initiate_outbound_call(
            phone_e164, lead, customer, business_settings, campaign
        )
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=503, detail=str(e))

    vapi_call_id = vapi_response.get("id")

    # Create Call record
    call = Call(
        organization_id=current_user.organization_id,
        lead_id=lead.id,
        customer_id=customer.id,
        vapi_call_id=vapi_call_id,
        status=CallStatus.initiated,
        direction="outbound",
        call_metadata={"vapi_response": vapi_response},
    )
    db.add(call)

    # Update lead status
    if lead.status == LeadStatus.new:
        lead.status = LeadStatus.contacted

    await db.commit()
    await db.refresh(call)
    return CallResponse.model_validate(call)


@router.get("", response_model=CallListResponse)
async def list_calls(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    lead_id: Optional[uuid.UUID] = None,
    status: Optional[str] = None,
):
    from sqlalchemy import func
    query = select(Call).where(Call.organization_id == current_user.organization_id)
    if lead_id:
        query = query.where(Call.lead_id == lead_id)
    if status:
        query = query.where(Call.status == status)

    total_res = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_res.scalar_one()

    result = await db.execute(
        query.order_by(Call.created_at.desc()).offset((page - 1) * per_page).limit(per_page)
    )
    calls = result.scalars().all()
    pages = (total + per_page - 1) // per_page
    return CallListResponse(
        items=[CallResponse.model_validate(c) for c in calls],
        total=total, page=page, per_page=per_page, pages=pages,
    )


@router.get("/{call_id}", response_model=CallResponse)
async def get_call(
    call_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Call).where(Call.id == call_id, Call.organization_id == current_user.organization_id)
        .options(selectinload(Call.transcript), selectinload(Call.summary))
    )
    call = result.scalar_one_or_none()
    if not call:
        raise HTTPException(status_code=404, detail="Call not found")
    return CallResponse.model_validate(call)


@router.get("/{call_id}/transcript", response_model=TranscriptResponse)
async def get_transcript(
    call_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CallTranscript).where(
            CallTranscript.call_id == call_id,
            CallTranscript.organization_id == current_user.organization_id,
        )
    )
    transcript = result.scalar_one_or_none()
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not yet available")
    return TranscriptResponse.model_validate(transcript)


@router.get("/{call_id}/summary", response_model=SummaryResponse)
async def get_summary(
    call_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(CallSummary).where(
            CallSummary.call_id == call_id,
            CallSummary.organization_id == current_user.organization_id,
        )
    )
    summary = result.scalar_one_or_none()
    if not summary:
        raise HTTPException(status_code=404, detail="Call summary not yet available")
    return SummaryResponse.model_validate(summary)


# Import Campaign here to avoid circular import
from app.models.campaign import Campaign
