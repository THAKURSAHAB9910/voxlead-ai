from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.models.followup import FollowUpPriority, FollowUpStatus


class FollowUpBase(BaseModel):
    title: str
    description: Optional[str] = None
    due_date: datetime
    priority: FollowUpPriority = FollowUpPriority.medium
    callback_preference: Optional[str] = None


class FollowUpCreate(FollowUpBase):
    lead_id: uuid.UUID
    call_id: Optional[uuid.UUID] = None


class FollowUpResponse(FollowUpBase):
    id: uuid.UUID
    organization_id: uuid.UUID
    lead_id: uuid.UUID
    call_id: Optional[uuid.UUID]
    status: FollowUpStatus
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FollowUpUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[datetime] = None
    priority: Optional[FollowUpPriority] = None
    status: Optional[FollowUpStatus] = None
    callback_preference: Optional[str] = None
