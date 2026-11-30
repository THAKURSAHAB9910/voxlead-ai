from __future__ import annotations

import uuid
from typing import Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.call import Call, CallStatus, CallTranscript, CallSummary
from app.models.customer import Customer, Lead

log = structlog.get_logger()


async def get_call_by_id(db: AsyncSession, call_id: uuid.UUID, org_id: uuid.UUID) -> Optional[Call]:
    result = await db.execute(
        select(Call)
        .where(Call.id == call_id, Call.organization_id == org_id)
        .options(selectinload(Call.transcript), selectinload(Call.summary))
    )
    return result.scalar_one_or_none()


async def list_calls(
    db: AsyncSession,
    org_id: uuid.UUID,
    lead_id: Optional[uuid.UUID] = None,
    status: Optional[str] = None,
    page: int = 1,
    per_page: int = 20,
) -> tuple[list[Call], int]:
    from sqlalchemy import func

    query = select(Call).where(Call.organization_id == org_id)
    if lead_id:
        query = query.where(Call.lead_id == lead_id)
    if status:
        query = query.where(Call.status == status)

    total_res = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_res.scalar_one()

    result = await db.execute(
        query.order_by(Call.created_at.desc()).offset((page - 1) * per_page).limit(per_page)
    )
    items = result.scalars().all()
    return items, total
