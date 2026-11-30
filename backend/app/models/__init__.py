from __future__ import annotations

# Import all models so Alembic can discover them
from app.models.organization import Organization, User, BusinessSettings  # noqa: F401
from app.models.customer import Customer, Lead  # noqa: F401
from app.models.call import Call, CallTranscript, CallSummary  # noqa: F401
from app.models.campaign import Campaign, CampaignLead  # noqa: F401
from app.models.document import Document, DocumentChunk  # noqa: F401
from app.models.followup import FollowUp  # noqa: F401
from app.models.audit import AuditLog  # noqa: F401
from app.models.webhook import WebhookEvent  # noqa: F401

__all__ = [
    "Organization",
    "User",
    "BusinessSettings",
    "Customer",
    "Lead",
    "Call",
    "CallTranscript",
    "CallSummary",
    "Campaign",
    "CampaignLead",
    "Document",
    "DocumentChunk",
    "FollowUp",
    "AuditLog",
    "WebhookEvent",
]
