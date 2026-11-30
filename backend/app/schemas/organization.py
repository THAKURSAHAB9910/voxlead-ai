from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class OrganizationBase(BaseModel):
    name: str
    slug: str
    timezone: str = "UTC"


class OrganizationResponse(OrganizationBase):
    id: uuid.UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OrganizationUpdate(BaseModel):
    name: Optional[str] = None
    timezone: Optional[str] = None


class BusinessSettingsBase(BaseModel):
    company_name: str
    company_description: Optional[str] = None
    industry: Optional[str] = None
    phone_number: Optional[str] = None
    language: str = "en"
    vapi_assistant_id: Optional[str] = None
    system_prompt: Optional[str] = None


class BusinessSettingsResponse(BusinessSettingsBase):
    id: uuid.UUID
    organization_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BusinessSettingsUpdate(BaseModel):
    company_name: Optional[str] = None
    company_description: Optional[str] = None
    industry: Optional[str] = None
    phone_number: Optional[str] = None
    language: Optional[str] = None
    vapi_assistant_id: Optional[str] = None
    system_prompt: Optional[str] = None
