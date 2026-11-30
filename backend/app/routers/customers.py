from __future__ import annotations

import uuid
from typing import Annotated, List, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError
from app.database import get_db
from app.dependencies import get_current_active_user
from app.models.customer import Customer, Lead, LeadStatus
from app.models.organization import User
from app.schemas.lead import CustomerCreate, CustomerResponse, CustomerUpdate
from app.utils.phone import normalize_phone
from pydantic import BaseModel

log = structlog.get_logger()

router = APIRouter(prefix="/customers", tags=["customers"])


class CustomerListResponse(BaseModel):
    items: List[CustomerResponse]
    total: int
    page: int
    per_page: int
    pages: int


@router.get("", response_model=CustomerListResponse)
async def list_customers(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
):
    from app.services.lead_service import list_customers
    items, total = await list_customers(db, current_user.organization_id, search=search, page=page, per_page=per_page)
    pages = (total + per_page - 1) // per_page
    return CustomerListResponse(
        items=[CustomerResponse.model_validate(c) for c in items],
        total=total, page=page, per_page=per_page, pages=pages,
    )


@router.post("", response_model=CustomerResponse, status_code=201)
async def create_customer(
    body: CustomerCreate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    try:
        normalized = normalize_phone(body.phone)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid phone number: {body.phone}")

    existing = await db.execute(
        select(Customer).where(Customer.organization_id == current_user.organization_id, Customer.phone == normalized)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A customer with this phone already exists")

    customer = Customer(
        organization_id=current_user.organization_id,
        full_name=body.full_name,
        phone=normalized,
        email=body.email,
        company=body.company,
        notes=body.notes,
    )
    db.add(customer)
    await db.commit()
    await db.refresh(customer)
    return CustomerResponse.model_validate(customer)


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer(
    customer_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Customer).where(Customer.id == customer_id, Customer.organization_id == current_user.organization_id)
    )
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return CustomerResponse.model_validate(customer)


@router.put("/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: uuid.UUID,
    body: CustomerUpdate,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Customer).where(Customer.id == customer_id, Customer.organization_id == current_user.organization_id)
    )
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    if body.phone and body.phone != customer.phone:
        try:
            normalized = normalize_phone(body.phone)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid phone number: {body.phone}")
        dup = await db.execute(
            select(Customer).where(Customer.organization_id == current_user.organization_id, Customer.phone == normalized, Customer.id != customer_id)
        )
        if dup.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Phone number already in use by another customer")
        customer.phone = normalized

    for field, value in body.model_dump(exclude_none=True, exclude={"phone"}).items():
        setattr(customer, field, value)

    await db.commit()
    await db.refresh(customer)
    return CustomerResponse.model_validate(customer)


@router.delete("/{customer_id}", status_code=204)
async def delete_customer(
    customer_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Customer).where(Customer.id == customer_id, Customer.organization_id == current_user.organization_id)
    )
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    # Block if active leads exist
    active_statuses = [LeadStatus.new, LeadStatus.contacted, LeadStatus.qualified, LeadStatus.interested, LeadStatus.follow_up_required]
    leads_check = await db.execute(
        select(func.count(Lead.id)).where(Lead.customer_id == customer_id, Lead.status.in_(active_statuses))
    )
    active_count = leads_check.scalar_one()
    if active_count > 0:
        raise HTTPException(status_code=409, detail=f"Cannot delete customer with {active_count} active lead(s)")

    await db.delete(customer)
    await db.commit()
