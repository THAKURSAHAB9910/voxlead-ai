from __future__ import annotations

import uuid
from typing import Optional

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.campaign import Campaign, CampaignLead, CampaignLeadStatus, CampaignStatus
from app.models.customer import Lead

log = structlog.get_logger()


async def get_campaign(db: AsyncSession, campaign_id: uuid.UUID, org_id: uuid.UUID) -> Optional[Campaign]:
    result = await db.execute(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.organization_id == org_id)
    )
    return result.scalar_one_or_none()


async def assign_leads_to_campaign(
    db: AsyncSession, campaign_id: uuid.UUID, org_id: uuid.UUID, lead_ids: list[uuid.UUID]
) -> int:
    added = 0
    for lead_id in lead_ids:
        lead_res = await db.execute(
            select(Lead).where(Lead.id == lead_id, Lead.organization_id == org_id)
        )
        if not lead_res.scalar_one_or_none():
            continue

        existing = await db.execute(
            select(CampaignLead).where(CampaignLead.campaign_id == campaign_id, CampaignLead.lead_id == lead_id)
        )
        if existing.scalar_one_or_none():
            continue

        db.add(CampaignLead(campaign_id=campaign_id, lead_id=lead_id, status=CampaignLeadStatus.pending))
        added += 1

    await db.commit()
    return added
