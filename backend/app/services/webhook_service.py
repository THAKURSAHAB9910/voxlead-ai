from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.call import Call, CallStatus, CallSummary, CallTranscript
from app.models.customer import Lead, LeadStatus
from app.models.followup import FollowUp, FollowUpPriority, FollowUpStatus
from app.models.webhook import WebhookEvent

log = structlog.get_logger()


async def _get_call_by_vapi_id(db: AsyncSession, vapi_call_id: str) -> Optional[Call]:
    result = await db.execute(select(Call).where(Call.vapi_call_id == vapi_call_id))
    return result.scalar_one_or_none()


async def handle_call_started(db: AsyncSession, payload: dict) -> None:
    vapi_call_id = payload.get("call", {}).get("id") or payload.get("callId")
    if not vapi_call_id:
        return
    call = await _get_call_by_vapi_id(db, vapi_call_id)
    if call:
        call.status = CallStatus.in_progress
        call.started_at = datetime.now(timezone.utc)
        await db.commit()
        log.info("call_started", call_id=str(call.id))


async def handle_call_ended(db: AsyncSession, payload: dict) -> None:
    call_data = payload.get("call", {})
    vapi_call_id = call_data.get("id") or payload.get("callId")
    if not vapi_call_id:
        return
    call = await _get_call_by_vapi_id(db, vapi_call_id)
    if not call:
        return

    ended_reason = call_data.get("endedReason", "")
    duration = call_data.get("duration") or call_data.get("durationSeconds")

    if ended_reason in ("customer-did-not-answer", "no-answer"):
        call.status = CallStatus.no_answer
    elif ended_reason in ("error", "failed"):
        call.status = CallStatus.failed
        call.failure_reason = ended_reason
    else:
        call.status = CallStatus.completed

    call.ended_at = datetime.now(timezone.utc)
    if duration:
        call.duration_seconds = int(duration)

    await db.commit()
    log.info("call_ended", call_id=str(call.id), status=call.status.value)

    if call.status == CallStatus.completed:
        asyncio.create_task(process_call_completion(db, call.id, vapi_call_id, call.organization_id))


async def handle_transcript(db: AsyncSession, payload: dict) -> None:
    call_data = payload.get("call", {})
    vapi_call_id = call_data.get("id") or payload.get("callId")
    transcript_text = payload.get("transcript") or payload.get("transcriptText", "")

    if not vapi_call_id or not transcript_text:
        return

    call = await _get_call_by_vapi_id(db, vapi_call_id)
    if not call:
        return

    result = await db.execute(select(CallTranscript).where(CallTranscript.call_id == call.id))
    existing = result.scalar_one_or_none()
    if existing:
        existing.transcript_text = transcript_text
    else:
        db.add(CallTranscript(call_id=call.id, organization_id=call.organization_id, transcript_text=transcript_text))
    await db.commit()
    log.info("transcript_saved", call_id=str(call.id))


async def handle_tool_calls(db: AsyncSession, payload: dict) -> dict:
    """Execute Vapi tool calls and return results."""
    from app.services.rag_service import rag_service

    tool_calls = payload.get("toolCalls") or payload.get("toolCallList", [])
    call_data = payload.get("call", {})
    vapi_call_id = call_data.get("id") or payload.get("callId")

    call = None
    if vapi_call_id:
        call = await _get_call_by_vapi_id(db, vapi_call_id)

    results = []
    for tool_call in tool_calls:
        tool_call_id = tool_call.get("id")
        fn = tool_call.get("function", {})
        name = fn.get("name", "")
        raw_args = fn.get("arguments", "{}")
        try:
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
        except Exception:
            args = {}

        result_str = ""
        try:
            if name == "search_knowledge_base":
                query = args.get("query", "")
                org_id = str(call.organization_id) if call else ""
                result_str = await rag_service.search_for_vapi_tool(org_id, query)

            elif name == "qualify_lead" and call:
                lead_res = await db.execute(select(Lead).where(Lead.id == call.lead_id))
                lead = lead_res.scalar_one_or_none()
                if lead:
                    if args.get("interest_level"):
                        lead.interest_level = args["interest_level"]
                    if "budget_confirmed" in args:
                        lead.budget_confirmed = bool(args["budget_confirmed"])
                    if args.get("requirements"):
                        lead.requirements = args["requirements"]
                    if args.get("purchase_timeline"):
                        lead.purchase_timeline = args["purchase_timeline"]
                    if args.get("objections"):
                        lead.objections = args["objections"]
                    await db.commit()
                result_str = "Lead qualification recorded successfully."

            elif name == "schedule_followup" and call:
                due_date = datetime.now(timezone.utc) + timedelta(days=1)
                fu = FollowUp(
                    organization_id=call.organization_id,
                    lead_id=call.lead_id,
                    call_id=call.id,
                    title=args.get("title", "Follow-up call"),
                    description=args.get("description"),
                    due_date=due_date,
                    priority=FollowUpPriority(args.get("priority", "medium")),
                    callback_preference=args.get("callback_preference"),
                    status=FollowUpStatus.pending,
                )
                db.add(fu)
                await db.commit()
                result_str = "Follow-up task scheduled successfully."

            elif name == "update_lead_status" and call:
                new_status_str = args.get("status", "")
                status_map = {
                    "Qualified": LeadStatus.qualified,
                    "Interested": LeadStatus.interested,
                    "Follow-up Required": LeadStatus.follow_up_required,
                    "Converted": LeadStatus.converted,
                    "Not Interested": LeadStatus.not_interested,
                    "Invalid": LeadStatus.invalid,
                }
                new_status = status_map.get(new_status_str)
                if new_status and call.lead_id:
                    lead_res = await db.execute(select(Lead).where(Lead.id == call.lead_id))
                    lead = lead_res.scalar_one_or_none()
                    if lead:
                        lead.status = new_status
                        await db.commit()
                result_str = f"Lead status updated to {new_status_str}."

            else:
                result_str = f"Tool '{name}' executed."

        except Exception as exc:
            log.error("tool_execution_error", tool=name, error=str(exc))
            result_str = f"Error executing {name}: {str(exc)}"

        results.append({"toolCallId": tool_call_id, "result": result_str})

    return {"results": results}


async def process_call_completion(
    db: AsyncSession,
    call_id: uuid.UUID,
    vapi_call_id: str,
    org_id: uuid.UUID,
) -> None:
    """Post-call: fetch transcript, generate summary, score lead."""
    await asyncio.sleep(5)  # Wait for transcript

    try:
        result = await db.execute(select(CallTranscript).where(CallTranscript.call_id == call_id))
        transcript_obj = result.scalar_one_or_none()
        transcript_text = transcript_obj.transcript_text if transcript_obj else None

        if not transcript_text:
            from app.services.vapi_service import vapi_service
            transcript_text = await vapi_service.fetch_transcript(vapi_call_id)
            if transcript_text:
                if not transcript_obj:
                    db.add(CallTranscript(call_id=call_id, organization_id=org_id, transcript_text=transcript_text))
                    await db.commit()

        if not transcript_text:
            log.warning("no_transcript_available", call_id=str(call_id))
            return

        # Fetch lead for context
        call_res = await db.execute(select(Call).where(Call.id == call_id))
        call = call_res.scalar_one_or_none()
        if not call or not call.lead_id:
            return

        lead_res = await db.execute(select(Lead).where(Lead.id == call.lead_id))
        lead = lead_res.scalar_one_or_none()

        await generate_call_summary_and_score(db, call_id, transcript_text, lead, org_id)

    except Exception as exc:
        log.error("post_call_processing_failed", call_id=str(call_id), error=str(exc))


async def generate_call_summary_and_score(
    db: AsyncSession,
    call_id: uuid.UUID,
    transcript: str,
    lead: Optional[Lead],
    org_id: uuid.UUID,
) -> None:
    if not settings.OPENAI_API_KEY:
        return

    try:
        import openai
        client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

        prompt = f"""Analyze this sales call transcript and provide a structured analysis.

Transcript:
{transcript[:4000]}

Provide a JSON response with:
{{
  "summary": "2-3 sentence summary of the call",
  "outcome": "one of: interested, qualified, not_interested, follow_up_required, converted, no_answer",
  "sentiment": "one of: positive, neutral, negative, unknown",
  "intent": "customer's buying intent in one phrase",
  "objections": "main objections raised, or null",
  "follow_up_recommended": true or false,
  "interest_level": "one of: high, medium, low, none",
  "budget_confirmed": true or false,
  "purchase_timeline": "estimated timeline or null",
  "score": integer 0-100 (higher = more qualified),
  "score_explanation": "brief explanation of score factors"
}}

Scoring guide:
- Strong purchase intent: +25
- Budget confirmed: +20
- Clear requirements: +15
- Positive sentiment: +10
- Short timeline (< 1 month): +10
- Long/uncertain timeline: -10
- Major objections: -15
- Not interested: -40
- Invalid contact: -50"""

        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.1,
        )
        analysis = json.loads(response.choices[0].message.content)

        # Save summary
        result = await db.execute(select(CallSummary).where(CallSummary.call_id == call_id))
        existing_summary = result.scalar_one_or_none()
        if not existing_summary:
            summary_obj = CallSummary(
                call_id=call_id,
                organization_id=org_id,
                summary=analysis.get("summary", ""),
                outcome=analysis.get("outcome", "unknown"),
                sentiment=analysis.get("sentiment", "unknown"),
                intent=analysis.get("intent"),
                objections=analysis.get("objections"),
                follow_up_recommended=analysis.get("follow_up_recommended", False),
            )
            db.add(summary_obj)

        # Update lead with AI-extracted data
        if lead:
            lead.score = max(0, min(100, analysis.get("score", 50)))
            lead.score_explanation = analysis.get("score_explanation")
            if analysis.get("interest_level") and not lead.interest_level:
                lead.interest_level = analysis["interest_level"]
            if analysis.get("budget_confirmed") and not lead.budget_confirmed:
                lead.budget_confirmed = analysis["budget_confirmed"]
            if analysis.get("purchase_timeline") and not lead.purchase_timeline:
                lead.purchase_timeline = analysis["purchase_timeline"]

        await db.commit()
        log.info("call_analysis_complete", call_id=str(call_id), score=analysis.get("score"))

    except Exception as exc:
        log.error("call_analysis_failed", call_id=str(call_id), error=str(exc))
