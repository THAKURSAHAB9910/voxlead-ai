from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, JSON, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CallStatus(str, enum.Enum):
    initiated = "initiated"
    in_progress = "in_progress"
    completed = "completed"
    failed = "failed"
    no_answer = "no_answer"


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("leads.id", ondelete="SET NULL"), nullable=True
    )
    customer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    vapi_call_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True, index=True)
    status: Mapped[CallStatus] = mapped_column(Enum(CallStatus), nullable=False, server_default="initiated")
    direction: Mapped[str] = mapped_column(String(20), nullable=False, server_default="outbound")
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    call_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    organization: Mapped["Organization"] = relationship("Organization", lazy="select")
    lead: Mapped["Lead | None"] = relationship("Lead", back_populates="calls")
    customer: Mapped["Customer | None"] = relationship("Customer", back_populates="calls")
    transcript: Mapped["CallTranscript | None"] = relationship(
        "CallTranscript", back_populates="call", uselist=False, lazy="select"
    )
    summary: Mapped["CallSummary | None"] = relationship(
        "CallSummary", back_populates="call", uselist=False, lazy="select"
    )
    follow_ups: Mapped[list["FollowUp"]] = relationship("FollowUp", back_populates="call", lazy="select")

    __table_args__ = (
        Index("ix_calls_organization_id", "organization_id"),
        Index("ix_calls_status", "status"),
        Index("ix_calls_lead_id", "lead_id"),
    )

    def __repr__(self) -> str:
        return f"<Call {self.id} status={self.status}>"


class CallTranscript(Base):
    __tablename__ = "call_transcripts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("calls.id", ondelete="CASCADE"), nullable=False
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    transcript_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    call: Mapped["Call"] = relationship("Call", back_populates="transcript")

    __table_args__ = (Index("ix_call_transcripts_organization_id", "organization_id"),)


class CallSummary(Base):
    __tablename__ = "call_summaries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    call_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("calls.id", ondelete="CASCADE"), nullable=False
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    outcome: Mapped[str] = mapped_column(String(100), nullable=False)
    sentiment: Mapped[str] = mapped_column(String(20), nullable=False, server_default="unknown")
    intent: Mapped[str | None] = mapped_column(String(100), nullable=True)
    objections: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_recommended: Mapped[bool] = mapped_column(nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    call: Mapped["Call"] = relationship("Call", back_populates="summary")

    __table_args__ = (Index("ix_call_summaries_organization_id", "organization_id"),)
