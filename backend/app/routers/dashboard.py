from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated

import structlog
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_active_user
from app.models.call import Call, CallStatus
from app.models.campaign import Campaign, CampaignStatus
from app.models.customer import Lead, LeadStatus
from app.models.followup import FollowUp, FollowUpStatus
from app.models.organization import User

log = structlog.get_logger()

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview")
async def get_dashboard_overview(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    """Return real database-driven dashboard metrics."""
    org_id = current_user.organization_id
    now = datetime.now(timezone.utc)
    thirty_days_ago = now - timedelta(days=30)

    # Leads metrics
    total_leads = (await db.execute(select(func.count(Lead.id)).where(Lead.organization_id == org_id))).scalar_one()
    qualified_leads = (await db.execute(select(func.count(Lead.id)).where(Lead.organization_id == org_id, Lead.status.in_([LeadStatus.qualified, LeadStatus.interested])))).scalar_one()
    converted_leads = (await db.execute(select(func.count(Lead.id)).where(Lead.organization_id == org_id, Lead.status == LeadStatus.converted))).scalar_one()
    new_leads = (await db.execute(select(func.count(Lead.id)).where(Lead.organization_id == org_id, Lead.status == LeadStatus.new))).scalar_one()

    # Calls metrics
    total_calls = (await db.execute(select(func.count(Call.id)).where(Call.organization_id == org_id))).scalar_one()
    successful_calls = (await db.execute(select(func.count(Call.id)).where(Call.organization_id == org_id, Call.status == CallStatus.completed))).scalar_one()
    failed_calls = (await db.execute(select(func.count(Call.id)).where(Call.organization_id == org_id, Call.status.in_([CallStatus.failed, CallStatus.no_answer])))).scalar_one()

    avg_duration_res = await db.execute(
        select(func.avg(Call.duration_seconds)).where(Call.organization_id == org_id, Call.status == CallStatus.completed, Call.duration_seconds.is_not(None))
    )
    avg_duration = avg_duration_res.scalar_one() or 0

    # Follow-ups
    pending_followups = (await db.execute(select(func.count(FollowUp.id)).where(FollowUp.organization_id == org_id, FollowUp.status == FollowUpStatus.pending))).scalar_one()
    overdue_followups = (await db.execute(select(func.count(FollowUp.id)).where(FollowUp.organization_id == org_id, FollowUp.status == FollowUpStatus.pending, FollowUp.due_date < now))).scalar_one()

    # Campaigns
    active_campaigns = (await db.execute(select(func.count(Campaign.id)).where(Campaign.organization_id == org_id, Campaign.status == CampaignStatus.active))).scalar_one()
    total_campaigns = (await db.execute(select(func.count(Campaign.id)).where(Campaign.organization_id == org_id))).scalar_one()

    conversion_rate = round((converted_leads / total_leads * 100), 1) if total_leads > 0 else 0.0
    call_success_rate = round((successful_calls / total_calls * 100), 1) if total_calls > 0 else 0.0

    # Lead status breakdown
    status_breakdown_res = await db.execute(
        select(Lead.status, func.count(Lead.id)).where(Lead.organization_id == org_id).group_by(Lead.status)
    )
    status_breakdown = {row[0].value: row[1] for row in status_breakdown_res.all()}

    # Calls per day (last 7 days)
    calls_per_day = []
    for i in range(6, -1, -1):
        day_start = (now - timedelta(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        count_res = await db.execute(
            select(func.count(Call.id)).where(
                Call.organization_id == org_id,
                Call.created_at >= day_start,
                Call.created_at < day_end,
            )
        )
        calls_per_day.append({
            "date": day_start.strftime("%Y-%m-%d"),
            "calls": count_res.scalar_one() or 0,
        })

    # Lead source breakdown
    source_breakdown_res = await db.execute(
        select(Lead.source, func.count(Lead.id))
        .where(Lead.organization_id == org_id, Lead.source.is_not(None))
        .group_by(Lead.source)
        .limit(10)
    )
    source_breakdown = [{"source": row[0] or "Unknown", "count": row[1]} for row in source_breakdown_res.all()]

    return {
        "leads": {
            "total": total_leads,
            "new": new_leads,
            "qualified": qualified_leads,
            "converted": converted_leads,
            "conversion_rate": conversion_rate,
            "status_breakdown": status_breakdown,
        },
        "calls": {
            "total": total_calls,
            "successful": successful_calls,
            "failed": failed_calls,
            "success_rate": call_success_rate,
            "avg_duration_seconds": round(avg_duration),
            "per_day": calls_per_day,
        },
        "followups": {
            "pending": pending_followups,
            "overdue": overdue_followups,
        },
        "campaigns": {
            "active": active_campaigns,
            "total": total_campaigns,
        },
        "source_breakdown": source_breakdown,
    }
