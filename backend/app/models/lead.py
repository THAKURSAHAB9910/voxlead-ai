from __future__ import annotations

# Re-export Lead and LeadStatus from customer module for backward compat
from app.models.customer import Lead, LeadStatus  # noqa: F401
