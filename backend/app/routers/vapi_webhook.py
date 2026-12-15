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


@router.post("/chat-turn")
async def live_voice_chat_turn(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Dynamic conversational turn endpoint for the in-browser 'Talk with AI' live voice demo.
    Adapts strictly to the configured company_name, role, system_prompt, and uploaded knowledge chunks.
    """
    from app.models.organization import Organization, BusinessSettings, User
    from app.models.customer import Lead, LeadStatus, Customer
    from app.models.call import Call, CallStatus, CallTranscript, CallSummary
    from app.models.document import DocumentChunk
    from app.core.security import decode_token

    body = await request.json()
    user_msg: str = (body.get("message") or "").strip()
    end_call: bool = bool(body.get("end_call", False))
    transcript: str = body.get("transcript") or ""
    lead_name: str = body.get("lead_name") or "Live Demo Prospect"
    lead_phone: str = body.get("lead_phone") or "+919811223344"
    custom_role: str = (body.get("role") or "").strip()
    custom_company: str = (body.get("company_name") or "").strip()
    custom_prompt: str = (body.get("system_prompt") or "").strip()
    custom_greeting: str = (body.get("greeting") or "").strip()
    lang_raw: str = (body.get("language") or "en").lower()
    lang = "hi" if lang_raw.startswith("hi") else ("pa" if lang_raw.startswith("pa") else "en")
    if any("\u0900" <= ch <= "\u097f" for ch in user_msg):
        lang = "hi"
    elif any("\u0a00" <= ch <= "\u0a7f" for ch in user_msg):
        lang = "pa"

    # Resolve authenticated organization if Bearer token is present
    org = None
    auth_header = request.headers.get("authorization") or ""
    if auth_header.lower().startswith("bearer "):
        try:
            payload = decode_token(auth_header.split(" ", 1)[1].strip())
            org_id_str = payload.get("org_id")
            if org_id_str:
                org_res = await db.execute(select(Organization).where(Organization.id == uuid.UUID(str(org_id_str))))
                org = org_res.scalar_one_or_none()
        except Exception:
            pass
    if not org:
        org_res = await db.execute(select(Organization).limit(1))
        org = org_res.scalar_one_or_none()
    if not org:
        org = Organization(name=custom_company or "VoxLead Demo Corp", slug="voxlead-demo-corp", timezone="Asia/Kolkata", is_active=True)
        db.add(org)
        await db.flush()

    settings_res = await db.execute(select(BusinessSettings).where(BusinessSettings.organization_id == org.id))
    bsettings = settings_res.scalar_one_or_none()
    company_name = custom_company or (bsettings.company_name if bsettings else org.name)
    agent_role = custom_role or (bsettings.industry if bsettings and bsettings.industry else "AI Sales Representative")
    role_prompt = custom_prompt or (bsettings.system_prompt if bsettings and bsettings.system_prompt else "")

    if end_call and transcript:
        cust_res = await db.execute(
            select(Customer).where(Customer.organization_id == org.id, Customer.phone == lead_phone)
        )
        cust = cust_res.scalar_one_or_none()
        if not cust:
            cust = Customer(organization_id=org.id, full_name=lead_name, phone=lead_phone)
            db.add(cust)
            await db.flush()

        lead = Lead(
            organization_id=org.id,
            customer_id=cust.id,
            notes=f"{company_name} ({agent_role}) Live Voice Call - {lead_name}",
            status=LeadStatus.qualified,
            source="live_voice_demo",
            score=88,
        )
        db.add(lead)
        await db.flush()

        call_rec = Call(
            organization_id=org.id,
            lead_id=lead.id,
            customer_id=cust.id,
            direction="inbound",
            status=CallStatus.completed,
            duration_seconds=max(30, len(transcript.splitlines()) * 12),
        )
        db.add(call_rec)
        await db.flush()
        db.add(CallTranscript(call_id=call_rec.id, organization_id=org.id, transcript_text=transcript))
        db.add(
            CallSummary(
                call_id=call_rec.id,
                organization_id=org.id,
                summary=f"Live voice call for {company_name} as {agent_role}. Lead qualified and saved.",
                outcome="demo_scheduled",
                intent="consultation_or_demo",
                sentiment="positive",
            )
        )
        await db.commit()
        return {"status": "saved", "reply": "Call saved to Leads and Call Logs!"}

    t = user_msg.lower()
    tools_used: list[str] = []

    # Check uploaded DocumentChunks in DB for grounded answers
    kb_snippet = ""
    try:
        chunks_res = await db.execute(
            select(DocumentChunk).where(DocumentChunk.organization_id == org.id).limit(20)
        )
        chunks = chunks_res.scalars().all()
        words = [w for w in t.replace("?", "").split() if len(w) > 3]
        best_chunk = None
        best_score = 0
        for ch in chunks:
            score = sum(1 for w in words if w in ch.content.lower())
            if score > best_score:
                best_score = score
                best_chunk = ch
        if best_chunk and best_score > 0:
            kb_snippet = best_chunk.content.strip()[:220]
    except Exception:
        pass

    if any(k in t for k in ["speak to a human", "transfer", "representative", "manager", "human agent", "इंसान", "एजेंट", "बात करा", "ਇਨਸਾਨ", "ਏਜੰਟ", "ਗੱਲ ਕਰਵਾ"]):
        tools_used.append("transfer_to_human")
        dest = bsettings.phone_number if bsettings and bsettings.phone_number else "+919876543210"
        if lang == "hi":
            reply = f"जी ज़रूर! {company_name} के {agent_role} के रूप में, मैं आपकी कॉल अभी हमारे सीनियर विशेषज्ञ से {dest} पर ट्रांसफर कर रही हूँ।"
        elif lang == "pa":
            reply = f"ਹਾਂਜੀ ਜ਼ਰੂਰ! {company_name} ਦੇ {agent_role} ਵਜੋਂ, ਮੈਂ ਤੁਹਾਡੀ ਕਾਲ ਹੁਣੇ ਸਾਡੇ ਸੀਨੀਅਰ ਮਾਹਿਰ ਨਾਲ {dest} ਤੇ ਟ੍ਰਾਂਸਫਰ ਕਰ ਰਹੀ ਹਾਂ।"
        else:
            reply = f"Of course! As the {agent_role} at {company_name}, I am transferring you to our senior specialist at {dest} right now."
    elif kb_snippet:
        tools_used.append("search_knowledge_base")
        reply = f"Based on our official {company_name} records: {kb_snippet}. Would you like to schedule a follow-up or ask anything else?"
    elif any(k in t for k in ["price", "cost", "plan", "pricing", "package", "how much", "fee", "budget", "rate", "फीस", "कीमत", "प्राइसिंग", "प्लान", "ਪ੍ਰਾਈਸ", "ਕੀਮਤ", "ਫੀਸ"]):
        tools_used.append("get_pricing_details")
        if lang == "hi":
            reply = f"{company_name} में हमारे {agent_role} के अनुसार: {role_prompt or 'हम आपकी ज़रूरत के हिसाब से बेहतरीन प्लान और कीमतें प्रदान करते हैं।' } क्या मैं कल के लिए आपका डेमो शेड्यूल करूँ?"
        elif lang == "pa":
            reply = f"{company_name} ਵਿੱਚ ਸਾਡੇ {agent_role} ਅਨੁਸਾਰ: {role_prompt or 'ਅਸੀਂ ਤੁਹਾਡੀ ਲੋੜ ਮੁਤਾਬਕ ਵਧੀਆ ਪਲਾਨ ਅਤੇ ਕੀਮਤਾਂ ਦਿੰਦੇ ਹਾਂ।'} ਕੀ ਮੈਂ ਕੱਲ੍ਹ ਲਈ ਤੁਹਾਡਾ ਡੈਮੋ ਬੁੱਕ ਕਰਾਂ?"
        elif role_prompt:
            reply = f"As the {agent_role} at {company_name}, here is how we work: {role_prompt} Would you like me to schedule a personalized session to share exact pricing?"
        else:
            reply = f"At {company_name}, our {agent_role} team tailors pricing to your exact requirements. Would you like to book a quick consultation tomorrow?"
    elif any(k in t for k in ["demo", "schedule", "book", "meeting", "tomorrow", "visit", "viewing", "appointment", "yes", "sure", "interested", "call back", "डेमो", "शेड्यूल", "बुक", "कल", "मीटिंग", "हाँ", "ਡੈਮੋ", "ਬੁੱਕ", "ਕੱਲ੍ਹ", "ਮੀਟਿੰਗ", "ਹਾਂਜੀ"]):
        tools_used.extend(["qualify_lead", "schedule_followup"])
        if lang == "hi":
            reply = f"बहुत बढ़िया! {company_name} के {agent_role} के रूप में मैंने आपकी रिक्वेस्ट क्वालिफ़ाई कर ली है और कल सुबह 11:00 बजे का सेशन शेड्यूल कर दिया है।"
        elif lang == "pa":
            reply = f"ਬਹੁਤ ਵਧੀਆ! {company_name} ਦੇ {agent_role} ਵਜੋਂ ਮੈਂ ਤੁਹਾਡੀ ਬੇਨਤੀ ਕੁਆਲੀਫਾਈ ਕਰ ਲਈ ਹੈ ਅਤੇ ਕੱਲ੍ਹ ਸਵੇਰੇ 11:00 ਵਜੇ ਦਾ ਸੈਸ਼ਨ ਬੁੱਕ ਕਰ ਦਿੱਤਾ ਹੈ।"
        else:
            reply = f"Done! As the {agent_role} for {company_name}, I have qualified your request and scheduled your session for tomorrow at 11:00 AM. We will send the details shortly. Anything else I can assist with?"
    elif any(k in t for k in ["expensive", "too much", "discount", "offer", "why", "महंगा", "डिस्काउंट", "ਮਹਿੰਗਾ", "ਡਿਸਕਾਊਂਟ"]):
        tools_used.append("handle_objection")
        pitch = f" {role_prompt}" if role_prompt else ""
        if lang == "hi":
            reply = f"मैं आपकी बात समझती हूँ! {company_name} में हम बेहतरीन वैल्यू और ROI पर ध्यान देते हैं। क्या आप 15 मिनट का डेमो देखना चाहेंगे?"
        elif lang == "pa":
            reply = f"ਮੈਂ ਤੁਹਾਡੀ ਗੱਲ ਸਮਝਦੀ ਹਾਂ! {company_name} ਵਿੱਚ ਅਸੀਂ ਵਧੀਆ ਵੈਲਿਊ ਅਤੇ ROI ਤੇ ਧਿਆਨ ਦਿੰਦੇ ਹਾਂ। ਕੀ ਤੁਸੀਂ 15 ਮਿੰਟ ਦਾ ਡੈਮੋ ਦੇਖਣਾ ਚਾਹੋਗੇ?"
        else:
            reply = f"I completely understand! At {company_name}, we focus on delivering measurable ROI.{pitch} Would a quick 15-minute walkthrough help you evaluate the value?"
    elif any(w in t for w in ["hi", "hello", "hey", "namaste", "नमस्ते", "ਸਤ ਸ੍ਰੀ ਅਕਾਲ"]) and len(t.split()) <= 4:
        if lang == "hi":
            reply = f"नमस्ते! {company_name} में आपका स्वागत है। मैं आपकी {agent_role} हूँ। आज मैं आपकी क्या मदद कर सकती हूँ?"
        elif lang == "pa":
            reply = f"ਸਤ ਸ੍ਰੀ ਅਕਾਲ! {company_name} ਵਿੱਚ ਤੁਹਾਡਾ ਸੁਆਗਤ ਹੈ। ਮੈਂ ਤੁਹਾਡੀ {agent_role} ਹਾਂ। ਅੱਜ ਮੈਂ ਤੁਹਾਡੀ ਕੀ ਮਦਦ ਕਰ ਸਕਦੀ ਹਾਂ?"
        else:
            greeting_line = custom_greeting or f"Hello! Thank you for reaching out to {company_name}."
            reply = f"{greeting_line} I am your {agent_role}. How can I help you today?"
    else:
        pitch = f" {role_prompt}" if role_prompt else ""
        if lang == "hi":
            reply = f"मैंने सुना आपने कहा: '{user_msg}'। {company_name} की {agent_role} के रूप में मैं आपको प्राइसिंग बता सकती हूँ या कल के लिए डेमो बुक कर सकती हूँ।"
        elif lang == "pa":
            reply = f"ਮੈਂ ਸੁਣਿਆ ਤੁਸੀਂ ਕਿਹਾ: '{user_msg}'। {company_name} ਦੀ {agent_role} ਵਜੋਂ ਮੈਂ ਤੁਹਾਨੂੰ ਪ੍ਰਾਈਸਿੰਗ ਦੱਸ ਸਕਦੀ ਹਾਂ ਜਾਂ ਕੱਲ੍ਹ ਲਈ ਡੈਮੋ ਬੁੱਕ ਕਰ ਸਕਦੀ ਹਾਂ।"
        else:
            reply = f"I heard you say '{user_msg}'. As the {agent_role} at {company_name},{pitch} I can answer questions about our offerings, share pricing, or schedule a session for tomorrow. What works best for you?"

    return {"reply": reply, "tools_used": tools_used, "company_name": company_name, "role": agent_role, "language": lang}
