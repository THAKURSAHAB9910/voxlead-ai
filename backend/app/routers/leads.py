from __future__ import annotations

import uuid
from typing import Annotated, List, Optional

import structlog
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ConflictError
from app.database import get_db
from app.dependencies import get_current_active_user
from app.models.customer import LeadStatus
from app.models.organization import User
from app.schemas.lead import (
    CSVImportResponse,
    LeadCreate,
    LeadListResponse,
    LeadResponse,
    LeadUpdate,
)
from app.services import lead_service

log = structlog.get_logger()

router = APIRouter(prefix="/leads", tags=["leads"])


@router.get("", response_model=LeadListResponse)
async def list_leads(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    source: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    campaign_id: Optional[uuid.UUID] = None,
):
    items, total = await lead_service.list_leads(
        db, current_user.organization_id,
        search=search, status=status, source=source,
        campaign_id=campaign_id, sort_by=sort_by, sort_order=sort_order,
        page=page, per_page=per_page,
    )
    pages = (total + per_page - 1) // per_page
    return LeadListResponse(
        items=[LeadResponse.model_validate(l) for l in items],
        total=total, page=page, per_page=per_page, pages=pages,
    )


@router.post("", response_model=LeadResponse, status_code=201)
async def create_lead(
    body: LeadCreate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    customer_name = customer_phone = customer_email = customer_company = None
    if body.customer:
        customer_name = body.customer.full_name
        customer_phone = body.customer.phone
        customer_email = body.customer.email
        customer_company = body.customer.company

    lead = await lead_service.create_lead(
        db, current_user.organization_id,
        customer_id=body.customer_id,
        source=body.source,
        notes=body.notes,
        consent_given=body.consent_given,
        campaign_id=body.campaign_id,
        customer_name=customer_name,
        customer_phone=customer_phone,
        customer_email=customer_email,
        customer_company=customer_company,
    )
    return LeadResponse.model_validate(lead)


@router.get("/{lead_id}", response_model=LeadResponse)
async def get_lead(
    lead_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        lead = await lead_service.get_lead(db, lead_id, current_user.organization_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return LeadResponse.model_validate(lead)


@router.put("/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: uuid.UUID,
    body: LeadUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        lead = await lead_service.update_lead(
            db, lead_id, current_user.organization_id, current_user.id,
            **body.model_dump(exclude_none=True),
        )
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return LeadResponse.model_validate(lead)


@router.delete("/{lead_id}", status_code=204)
async def delete_lead(
    lead_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        await lead_service.delete_lead(db, lead_id, current_user.organization_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{lead_id}/activity")
async def get_lead_activity(
    lead_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    timeline = await lead_service.get_lead_activity(db, lead_id, current_user.organization_id)
    return {"items": timeline}


@router.post("/import-csv", response_model=CSVImportResponse)
async def import_csv(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
    file: UploadFile = File(...),
):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted")
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 10MB)")
    result = await lead_service.import_leads_csv(db, current_user.organization_id, content)
    return CSVImportResponse(**result)


@router.get("/export/csv")
async def export_csv(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    import csv
    import io

    items, _ = await lead_service.list_leads(db, current_user.organization_id, page=1, per_page=10000)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "status", "source", "consent_given", "opted_out", "score", "customer_name", "customer_phone", "customer_email", "created_at"])
    for lead in items:
        cust = lead.customer
        writer.writerow([
            str(lead.id), lead.status.value, lead.source, lead.consent_given, lead.opted_out, lead.score,
            cust.full_name if cust else "", cust.phone if cust else "", cust.email if cust else "",
            lead.created_at.isoformat(),
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=leads_export.csv"},
    )
