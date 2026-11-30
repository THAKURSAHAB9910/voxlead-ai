from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional, List, Any

from pydantic import BaseModel

from app.models.customer import LeadStatus


class CustomerInline(BaseModel):
    full_name: str
    phone: str
    email: Optional[str] = None
    company: Optional[str] = None


class CustomerResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    full_name: str
    phone: str
    email: Optional[str] = None
    company: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CustomerCreate(BaseModel):
    full_name: str
    phone: str
    email: Optional[str] = None
    company: Optional[str] = None
    notes: Optional[str] = None


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    company: Optional[str] = None
    notes: Optional[str] = None


class LeadCreate(BaseModel):
    customer_id: Optional[uuid.UUID] = None
    customer: Optional[CustomerInline] = None
    source: Optional[str] = None
    notes: Optional[str] = None
    consent_given: bool = False
    campaign_id: Optional[uuid.UUID] = None


class LeadUpdate(BaseModel):
    status: Optional[LeadStatus] = None
    notes: Optional[str] = None
    assigned_to: Optional[uuid.UUID] = None
    consent_given: Optional[bool] = None
    opted_out: Optional[bool] = None
    score: Optional[int] = None
    interest_level: Optional[str] = None
    budget_confirmed: Optional[bool] = None
    requirements: Optional[str] = None
    purchase_timeline: Optional[str] = None
    objections: Optional[str] = None


class LeadResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    customer_id: Optional[uuid.UUID] = None
    customer: Optional[CustomerResponse] = None
    status: LeadStatus
    source: Optional[str] = None
    notes: Optional[str] = None
    consent_given: bool
    opted_out: bool
    campaign_id: Optional[uuid.UUID] = None
    assigned_to: Optional[uuid.UUID] = None
    score: Optional[int] = None
    score_explanation: Optional[str] = None
    interest_level: Optional[str] = None
    budget_confirmed: bool
    requirements: Optional[str] = None
    purchase_timeline: Optional[str] = None
    objections: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LeadListResponse(BaseModel):
    items: List[LeadResponse]
    total: int
    page: int
    per_page: int
    pages: int


class CSVImportError(BaseModel):
    row: int
    field: str
    message: str


class CSVImportResponse(BaseModel):
    imported: int
    skipped: int
    errors: List[CSVImportError]


class LeadActivityItem(BaseModel):
    type: str
    id: str
    created_at: str
    details: Optional[Any] = None
