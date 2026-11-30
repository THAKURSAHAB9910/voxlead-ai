from __future__ import annotations

import json
import uuid
from typing import Optional

import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.webhook import WebhookEvent
from app.services import webhook_service
from app.services.vapi_service import vapi_service

log = structlog.get_logger()

router = APIRouter(prefix="/vapi", tags=["vapi-webhook"])


@router.post("/webhook")
async def vapi_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_vapi_signature: Optional[str] = Header(None),
):
    """Receive and process Vapi webhook events."""
    payload_bytes = await request.body()

    # Verify signature
    if x_vapi_signature:
        if not vapi_service.verify_webhook_signature(payload_bytes, x_vapi_signature):
            log.warning("webhook_signature_invalid")
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        payload = json.loads(payload_bytes)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    # Determine event type and idempotency key
    message = payload.get("message", payload)
    event_type = message.get("type") or payload.get("type") or payload.get("event", "unknown")
    call_data = message.get("call", {}) or payload.get("call", {})
    vapi_call_id = call_data.get("id") or payload.get("callId") or "unknown"
    idempotency_key = f"{vapi_call_id}:{event_type}"

    # Idempotency check
    existing = await db.execute(
        select(WebhookEvent).where(WebhookEvent.idempotency_key == idempotency_key)
    )
    if existing.scalar_one_or_none():
        log.info("webhook_duplicate_skipped", key=idempotency_key)
        return {"status": "already_processed"}

    # Determine org from call metadata
    org_id = None
    metadata = call_data.get("assistantOverrides", {}).get("metadata", {}) or {}
    org_id_str = metadata.get("org_id")
    if org_id_str:
        try:
            org_id = uuid.UUID(org_id_str)
        except ValueError:
            pass

    # Record event
    event = WebhookEvent(
        organization_id=org_id,
        event_type=event_type,
        payload=payload,
        idempotency_key=idempotency_key,
        processed=False,
    )
    db.add(event)
    await db.commit()

    # Route to handlers — always return 200 to prevent Vapi retries
    result = {}
    error = None
    try:
        if event_type == "call-started":
            await webhook_service.handle_call_started(db, message)
        elif event_type == "call-ended":
            await webhook_service.handle_call_ended(db, message)
        elif event_type in ("transcript", "transcriptUpdate"):
            await webhook_service.handle_transcript(db, message)
        elif event_type == "tool-calls":
            result = await webhook_service.handle_tool_calls(db, message)
        else:
            log.info("webhook_unhandled_event", event_type=event_type)

        event.processed = True
        await db.commit()

    except Exception as exc:
        log.error("webhook_handler_error", event_type=event_type, error=str(exc))
        event.processing_error = str(exc)[:500]
        await db.commit()
        # Still return 200 so Vapi doesn't retry
        return {"status": "processing_error", "error": str(exc)[:100]}

    # For tool-calls, return the tool results directly
    if event_type == "tool-calls" and result:
        return result

    return {"status": "ok"}
