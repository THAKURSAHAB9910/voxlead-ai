from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class FollowUpPriority(str, enum.Enum):
    high = "high"
    medium = "medium"
    low = "low"


class FollowUpStatus(str, enum.Enum):
    pending = "pending"
    completed = "completed"
    overdue = "overdue"


class FollowUp(Base):
    __tablename__ = "follow_ups"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    lead_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("leads.id", ondelete="CASCADE"), nullable=False
    )
    call_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("calls.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    priority: Mapped[FollowUpPriority] = mapped_column(Enum(FollowUpPriority), nullable=False, server_default="medium")
    status: Mapped[FollowUpStatus] = mapped_column(Enum(FollowUpStatus), nullable=False, server_default="pending")
    callback_preference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    lead: Mapped["Lead"] = relationship("Lead", back_populates="follow_ups")
    call: Mapped["Call | None"] = relationship("Call", back_populates="follow_ups")

    __table_args__ = (
        Index("ix_follow_ups_organization_id", "organization_id"),
        Index("ix_follow_ups_status", "status"),
        Index("ix_follow_ups_lead_id", "lead_id"),
    )

    def __repr__(self) -> str:
        return f"<FollowUp {self.title}>"
