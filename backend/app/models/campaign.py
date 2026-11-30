from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Integer, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CampaignStatus(str, enum.Enum):
    draft = "draft"
    active = "active"
    paused = "paused"
    completed = "completed"


class CampaignLeadStatus(str, enum.Enum):
    pending = "pending"
    called = "called"
    completed = "completed"
    failed = "failed"
    skipped = "skipped"


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[CampaignStatus] = mapped_column(Enum(CampaignStatus), nullable=False, server_default="draft")
    script: Mapped[str] = mapped_column(Text, nullable=False)
    qualification_questions: Mapped[dict] = mapped_column(JSON, nullable=False, server_default="[]")
    max_calls_per_day: Mapped[int] = mapped_column(Integer, nullable=False, server_default="100")
    calling_start_hour: Mapped[int] = mapped_column(Integer, nullable=False, server_default="9")
    calling_end_hour: Mapped[int] = mapped_column(Integer, nullable=False, server_default="18")
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="2")
    timezone: Mapped[str] = mapped_column(String(50), nullable=False, server_default="UTC")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    organization: Mapped["Organization"] = relationship("Organization", back_populates="campaigns")
    leads: Mapped[list["Lead"]] = relationship("Lead", back_populates="campaign", lazy="select")
    campaign_leads: Mapped[list["CampaignLead"]] = relationship("CampaignLead", back_populates="campaign", lazy="select")

    __table_args__ = (
        Index("ix_campaigns_organization_id", "organization_id"),
        Index("ix_campaigns_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<Campaign {self.name}>"


class CampaignLead(Base):
    __tablename__ = "campaign_leads"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    campaign_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False
    )
    lead_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[CampaignLeadStatus] = mapped_column(Enum(CampaignLeadStatus), nullable=False, server_default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    campaign: Mapped["Campaign"] = relationship("Campaign", back_populates="campaign_leads")
    lead: Mapped["Lead"] = relationship("Lead", back_populates="campaign_leads")

    __table_args__ = (
        Index("ix_campaign_leads_campaign_id", "campaign_id"),
        Index("ix_campaign_leads_lead_id", "lead_id"),
        Index("ix_campaign_leads_status", "status"),
    )
