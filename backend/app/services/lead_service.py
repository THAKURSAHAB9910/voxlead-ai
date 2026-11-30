from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone
from typing import Optional

import structlog
from sqlalchemy import func, or_, select, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError
from app.models.audit import AuditLog
from app.models.call import Call
from app.models.campaign import Campaign
from app.models.customer import Customer, Lead, LeadStatus
from app.models.followup import FollowUp
from app.utils.phone import normalize_phone, is_valid_phone

log = structlog.get_logger()


# ── Customer helpers ─────────────────────────────────────────────────────────

async def find_or_create_customer(
    db: AsyncSession,
    org_id: uuid.UUID,
    phone: str,
    name: str,
    email: Optional[str] = None,
    company: Optional[str] = None,
) -> Customer:
    try:
        normalized = normalize_phone(phone)
    except ValueError:
        normalized = phone

    result = await db.execute(
        select(Customer).where(Customer.organization_id == org_id, Customer.phone == normalized)
    )
    existing = result.scalar_one_or_none()
    if existing:
        return existing

    customer = Customer(
        organization_id=org_id,
        full_name=name,
        phone=normalized,
        email=email,
        company=company,
    )
    db.add(customer)
    await db.flush()
    return customer


async def get_customer(db: AsyncSession, customer_id: uuid.UUID, org_id: uuid.UUID) -> Customer:
    result = await db.execute(
        select(Customer).where(Customer.id == customer_id, Customer.organization_id == org_id)
    )
    customer = result.scalar_one_or_none()
    if not customer:
        raise NotFoundError("Customer not found")
    return customer


async def list_customers(
    db: AsyncSession,
    org_id: uuid.UUID,
    search: Optional[str] = None,
    page: int = 1,
    per_page: int = 20,
):
    query = select(Customer).where(Customer.organization_id == org_id)
    if search:
        q = f"%{search}%"
        query = query.where(
            or_(Customer.full_name.ilike(q), Customer.phone.ilike(q), Customer.email.ilike(q), Customer.company.ilike(q))
        )
    total_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_result.scalar_one()
    query = query.order_by(Customer.created_at.desc()).offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    items = result.scalars().all()
    return items, total


# ── Lead CRUD ────────────────────────────────────────────────────────────────

async def create_lead(
    db: AsyncSession,
    org_id: uuid.UUID,
    customer_id: Optional[uuid.UUID],
    source: Optional[str],
    notes: Optional[str],
    consent_given: bool,
    campaign_id: Optional[uuid.UUID] = None,
    # inline customer fields
    customer_name: Optional[str] = None,
    customer_phone: Optional[str] = None,
    customer_email: Optional[str] = None,
    customer_company: Optional[str] = None,
) -> Lead:
    if not customer_id and customer_phone and customer_name:
        cust = await find_or_create_customer(db, org_id, customer_phone, customer_name, customer_email, customer_company)
        customer_id = cust.id

    lead = Lead(
        organization_id=org_id,
        customer_id=customer_id,
        status=LeadStatus.new,
        source=source,
        notes=notes,
        consent_given=consent_given,
        campaign_id=campaign_id,
    )
    db.add(lead)
    await db.commit()
    await db.refresh(lead)
    log.info("lead_created", lead_id=str(lead.id), org_id=str(org_id))
    return lead


async def get_lead(db: AsyncSession, lead_id: uuid.UUID, org_id: uuid.UUID) -> Lead:
    result = await db.execute(
        select(Lead)
        .where(Lead.id == lead_id, Lead.organization_id == org_id)
        .options(selectinload(Lead.customer), selectinload(Lead.calls), selectinload(Lead.follow_ups))
    )
    lead = result.scalar_one_or_none()
    if not lead:
        raise NotFoundError("Lead not found")
    return lead


async def update_lead(db: AsyncSession, lead_id: uuid.UUID, org_id: uuid.UUID, user_id: uuid.UUID, **kwargs) -> Lead:
    lead = await get_lead(db, lead_id, org_id)
    old_status = lead.status
    for field, value in kwargs.items():
        if value is not None:
            setattr(lead, field, value)

    if "status" in kwargs and kwargs["status"] != old_status:
        audit = AuditLog(
            organization_id=org_id,
            user_id=user_id,
            action="lead_status_changed",
            resource_type="lead",
            resource_id=str(lead_id),
            details={"from": old_status.value if old_status else None, "to": kwargs["status"].value if hasattr(kwargs["status"], "value") else kwargs["status"]},
        )
        db.add(audit)

    await db.commit()
    await db.refresh(lead)
    return lead


async def delete_lead(db: AsyncSession, lead_id: uuid.UUID, org_id: uuid.UUID) -> None:
    lead = await get_lead(db, lead_id, org_id)
    await db.delete(lead)
    await db.commit()


async def list_leads(
    db: AsyncSession,
    org_id: uuid.UUID,
    search: Optional[str] = None,
    status: Optional[str] = None,
    source: Optional[str] = None,
    campaign_id: Optional[uuid.UUID] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: int = 1,
    per_page: int = 20,
):
    query = (
        select(Lead)
        .join(Customer, Lead.customer_id == Customer.id, isouter=True)
        .where(Lead.organization_id == org_id)
        .options(selectinload(Lead.customer))
    )
    if status:
        query = query.where(Lead.status == status)
    if source:
        query = query.where(Lead.source == source)
    if campaign_id:
        query = query.where(Lead.campaign_id == campaign_id)
    if search:
        q = f"%{search}%"
        query = query.where(
            or_(Customer.full_name.ilike(q), Customer.phone.ilike(q), Customer.email.ilike(q))
        )

    total_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = total_result.scalar_one()

    sort_col = getattr(Lead, sort_by, Lead.created_at)
    if sort_order == "asc":
        query = query.order_by(sort_col.asc())
    else:
        query = query.order_by(sort_col.desc())

    query = query.offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    items = result.scalars().all()
    return items, total


async def get_lead_activity(db: AsyncSession, lead_id: uuid.UUID, org_id: uuid.UUID) -> list:
    # Calls
    calls_res = await db.execute(select(Call).where(Call.lead_id == lead_id, Call.organization_id == org_id).order_by(Call.created_at.desc()))
    calls = calls_res.scalars().all()

    # Follow-ups
    fu_res = await db.execute(select(FollowUp).where(FollowUp.lead_id == lead_id, FollowUp.organization_id == org_id).order_by(FollowUp.created_at.desc()))
    followups = fu_res.scalars().all()

    # Audit logs
    audit_res = await db.execute(select(AuditLog).where(AuditLog.resource_id == str(lead_id), AuditLog.organization_id == org_id).order_by(AuditLog.created_at.desc()))
    audits = audit_res.scalars().all()

    timeline = []
    for c in calls:
        timeline.append({"type": "call", "id": str(c.id), "status": c.status.value, "created_at": c.created_at.isoformat(), "duration_seconds": c.duration_seconds})
    for f in followups:
        timeline.append({"type": "followup", "id": str(f.id), "title": f.title, "status": f.status.value, "due_date": f.due_date.isoformat(), "created_at": f.created_at.isoformat()})
    for a in audits:
        timeline.append({"type": "audit", "id": str(a.id), "action": a.action, "details": a.details, "created_at": a.created_at.isoformat()})

    timeline.sort(key=lambda x: x["created_at"], reverse=True)
    return timeline


async def import_leads_csv(db: AsyncSession, org_id: uuid.UUID, file_content: bytes) -> dict:
    try:
        text = file_content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = file_content.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))
    imported = 0
    skipped = 0
    errors = []
    seen_phones = set()

    for row_num, row in enumerate(reader, start=2):
        name = (row.get("name") or row.get("full_name") or "").strip()
        phone = (row.get("phone") or row.get("phone_number") or "").strip()
        email = (row.get("email") or "").strip() or None
        source = (row.get("source") or "csv_import").strip()
        company = (row.get("company") or "").strip() or None

        if not name:
            errors.append({"row": row_num, "field": "name", "message": "Name is required"})
            skipped += 1
            continue
        if not phone:
            errors.append({"row": row_num, "field": "phone", "message": "Phone is required"})
            skipped += 1
            continue

        try:
            normalized_phone = normalize_phone(phone)
        except ValueError:
            errors.append({"row": row_num, "field": "phone", "message": f"Invalid phone number: {phone}"})
            skipped += 1
            continue

        if normalized_phone in seen_phones:
            errors.append({"row": row_num, "field": "phone", "message": f"Duplicate phone in file: {phone}"})
            skipped += 1
            continue
        seen_phones.add(normalized_phone)

        # Check DB duplicate
        existing = await db.execute(
            select(Customer).where(Customer.organization_id == org_id, Customer.phone == normalized_phone)
        )
        existing_cust = existing.scalar_one_or_none()
        if existing_cust:
            skipped += 1
            continue

        cust = Customer(organization_id=org_id, full_name=name, phone=normalized_phone, email=email, company=company)
        db.add(cust)
        await db.flush()

        lead = Lead(organization_id=org_id, customer_id=cust.id, source=source, status=LeadStatus.new, consent_given=False)
        db.add(lead)
        imported += 1

    await db.commit()
    log.info("csv_import", org_id=str(org_id), imported=imported, skipped=skipped, errors=len(errors))
    return {"imported": imported, "skipped": skipped, "errors": errors}
