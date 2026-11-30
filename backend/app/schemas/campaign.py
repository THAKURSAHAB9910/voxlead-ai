from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel

from app.models.campaign import CampaignStatus


class CampaignBase(BaseModel):
    name: str
    description: Optional[str] = None
    script: str
    qualification_questions: Any = []
    max_calls_per_day: int = 100
    calling_start_hour: int = 9
    calling_end_hour: int = 18
    retry_count: int = 2
    timezone: str = "UTC"


class CampaignCreate(CampaignBase):
    pass


class CampaignResponse(CampaignBase):
    id: uuid.UUID
    organization_id: uuid.UUID
    status: CampaignStatus
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    script: Optional[str] = None
    qualification_questions: Optional[Any] = None
    max_calls_per_day: Optional[int] = None
    calling_start_hour: Optional[int] = None
    calling_end_hour: Optional[int] = None
    retry_count: Optional[int] = None
    timezone: Optional[str] = None
