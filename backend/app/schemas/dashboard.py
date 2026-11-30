from __future__ import annotations

from pydantic import BaseModel


class DashboardStats(BaseModel):
    total_leads: int
    total_calls: int
    total_customers: int
    conversion_rate: float
    active_campaigns: int
    pending_followups: int


class PipelineStage(BaseModel):
    stage: str
    count: int
    percentage: float
