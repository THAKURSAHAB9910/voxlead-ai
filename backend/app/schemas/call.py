from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class OutboundCallRequest(BaseModel):
    lead_id: uuid.UUID
    campaign_id: Optional[uuid.UUID] = None
    override_script: Optional[str] = None


class CallResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    vapi_call_id: Optional[str] = None
    status: str
    direction: str
    duration_seconds: Optional[int] = None
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    failure_reason: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class CallListResponse(BaseModel):
    items: List[CallResponse]
    total: int
    page: int
    per_page: int
    pages: int


class TranscriptResponse(BaseModel):
    id: uuid.UUID
    call_id: uuid.UUID
    transcript_text: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SummaryResponse(BaseModel):
    id: uuid.UUID
    call_id: uuid.UUID
    summary: str
    outcome: str
    sentiment: str
    intent: Optional[str] = None
    objections: Optional[str] = None
    follow_up_recommended: bool
    created_at: datetime

    model_config = {"from_attributes": True}
