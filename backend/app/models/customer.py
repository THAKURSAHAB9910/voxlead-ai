from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class LeadStatus(str, enum.Enum):
    new = "New"
    contacted = "Contacted"
    qualified = "Qualified"
    interested = "Interested"
    follow_up_required = "Follow-up Required"
    converted = "Converted"
    not_interested = "Not Interested"
    invalid = "Invalid"


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    company: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    organization: Mapped["Organization"] = relationship("Organization", back_populates="customers")
    leads: Mapped[list["Lead"]] = relationship("Lead", back_populates="customer", lazy="select")
    calls: Mapped[list["Call"]] = relationship("Call", back_populates="customer", lazy="select")

    __table_args__ = (
        Index("ix_customers_organization_id", "organization_id"),
        Index("ix_customers_phone", "phone"),
    )

    def __repr__(self) -> str:
        return f"<Customer {self.full_name}>"


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[LeadStatus] = mapped_column(Enum(LeadStatus), nullable=False, server_default="New")
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True
    )
    consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    opted_out: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    interest_level: Mapped[str | None] = mapped_column(String(50), nullable=True)
    budget_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    purchase_timeline: Mapped[str | None] = mapped_column(String(100), nullable=True)
    objections: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    organization: Mapped["Organization"] = relationship("Organization", back_populates="leads")
    customer: Mapped["Customer | None"] = relationship("Customer", back_populates="leads")
    assignee: Mapped["User | None"] = relationship("User", foreign_keys=[assigned_to], back_populates="assigned_leads")
    campaign: Mapped["Campaign | None"] = relationship("Campaign", back_populates="leads")
    calls: Mapped[list["Call"]] = relationship("Call", back_populates="lead", lazy="select")
    follow_ups: Mapped[list["FollowUp"]] = relationship("FollowUp", back_populates="lead", lazy="select")
    campaign_leads: Mapped[list["CampaignLead"]] = relationship("CampaignLead", back_populates="lead", lazy="select")

    __table_args__ = (
        Index("ix_leads_organization_id", "organization_id"),
        Index("ix_leads_status", "status"),
        Index("ix_leads_customer_id", "customer_id"),
    )

    def __repr__(self) -> str:
        return f"<Lead {self.id} status={self.status}>"
