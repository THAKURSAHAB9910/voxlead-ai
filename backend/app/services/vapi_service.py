from __future__ import annotations

import hashlib
import hmac
import uuid
from typing import Optional

import httpx
import structlog

from app.config import settings
from app.models.campaign import Campaign
from app.models.customer import Customer, Lead
from app.models.organization import BusinessSettings

log = structlog.get_logger()


class VapiService:
    BASE_URL = "https://api.vapi.ai"

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {settings.VAPI_API_KEY}",
            "Content-Type": "application/json",
        }

    def build_assistant_config(
        self,
        lead: Lead,
        customer: Customer,
        business_settings: BusinessSettings,
        campaign: Optional[Campaign] = None,
        backend_url: Optional[str] = None,
    ) -> dict:
        burl = backend_url or settings.BACKEND_URL
        language = business_settings.language or "en"
        company = business_settings.company_name or "our company"

        system_prompt = f"""You are a professional outbound sales representative for {company}.

Company: {company}
Industry: {business_settings.company_description or 'N/A'}
You are calling: {customer.full_name}
Lead Source: {lead.source or 'Unknown'}

Your objectives:
1. Introduce yourself warmly and professionally.
2. Conduct a friendly, natural sales conversation.
3. Qualify the prospect: ask about interest, budget, needs, and timeline.
4. Answer product/service questions using the search_knowledge_base tool.
5. Record qualification findings using qualify_lead tool.
6. Create follow-up tasks when appropriate using schedule_followup.
7. Update lead status at the end of the call using update_lead_status.

CRITICAL RULES:
- NEVER invent prices, policies, or product specifications. Use search_knowledge_base for factual questions.
- If information is unavailable, say: "I'll follow up with the accurate details."
- Respect the customer if they are not interested — do not be pushy.
- Speak naturally and conversationally in {language} language.
- Keep responses concise — this is a phone call.
{f'Additional instructions: {business_settings.system_prompt}' if business_settings.system_prompt else ''}"""

        if campaign:
            system_prompt += f"\n\nCampaign script:\n{campaign.script}"
            if campaign.qualification_questions:
                qs = campaign.qualification_questions
                if isinstance(qs, list):
                    system_prompt += "\n\nQualification questions to ask:\n" + "\n".join(f"- {q}" for q in qs)

        webhook_url = f"{burl}/api/v1/vapi/webhook"

        tools = [
            {
                "type": "function",
                "function": {
                    "name": "search_knowledge_base",
                    "description": "Search the company knowledge base for product, service, pricing, or policy information. Use this before answering any factual question.",
                    "parameters": {
                        "type": "object",
                        "properties": {"query": {"type": "string", "description": "The question to search for"}},
                        "required": ["query"],
                    },
                },
                "server": {"url": webhook_url},
            },
            {
                "type": "function",
                "function": {
                    "name": "qualify_lead",
                    "description": "Record lead qualification information gathered during the call.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "interest_level": {"type": "string", "enum": ["high", "medium", "low", "none"]},
                            "budget_confirmed": {"type": "boolean"},
                            "requirements": {"type": "string"},
                            "purchase_timeline": {"type": "string"},
                            "objections": {"type": "string"},
                        },
                    },
                },
                "server": {"url": webhook_url},
            },
            {
                "type": "function",
                "function": {
                    "name": "schedule_followup",
                    "description": "Schedule a follow-up task for this lead.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "description": {"type": "string"},
                            "priority": {"type": "string", "enum": ["high", "medium", "low"]},
                            "callback_preference": {"type": "string"},
                        },
                        "required": ["title"],
                    },
                },
                "server": {"url": webhook_url},
            },
            {
                "type": "function",
                "function": {
                    "name": "update_lead_status",
                    "description": "Update the lead CRM status based on the conversation outcome.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "status": {
                                "type": "string",
                                "enum": ["Qualified", "Interested", "Follow-up Required", "Converted", "Not Interested", "Invalid"],
                            }
                        },
                        "required": ["status"],
                    },
                },
                "server": {"url": webhook_url},
            },
        ]

        voice_config = {"provider": "11labs", "voiceId": "rachel"}
        if language == "hi":
            voice_config = {"provider": "openai", "voiceId": "nova"}

        first_message = f"Hello, is this {customer.full_name}? This is calling from {company}. I hope I'm not catching you at a bad time — do you have a moment to chat?"

        return {
            "model": {
                "provider": "openai",
                "model": "gpt-4o-mini",
                "messages": [{"role": "system", "content": system_prompt}],
                "temperature": 0.3,
            },
            "voice": voice_config,
            "tools": tools,
            "firstMessage": first_message,
            "endCallPhrases": ["goodbye", "bye", "hang up", "end call"],
            "maxDurationSeconds": 1800,
            "backgroundDenoisingEnabled": True,
            "recordingEnabled": True,
        }

    async def initiate_outbound_call(
        self,
        phone_number: str,
        lead: Lead,
        customer: Customer,
        business_settings: BusinessSettings,
        campaign: Optional[Campaign] = None,
    ) -> dict:
        if not settings.VAPI_API_KEY:
            raise ValueError("VAPI_API_KEY is not configured")
        if not settings.VAPI_PHONE_NUMBER_ID:
            raise ValueError("VAPI_PHONE_NUMBER_ID is not configured")

        assistant_config = self.build_assistant_config(lead, customer, business_settings, campaign)

        payload = {
            "phoneNumberId": settings.VAPI_PHONE_NUMBER_ID,
            "customer": {"number": phone_number, "name": customer.full_name},
            "assistant": assistant_config,
            "assistantOverrides": {
                "metadata": {
                    "lead_id": str(lead.id),
                    "org_id": str(lead.organization_id),
                    "customer_id": str(customer.id) if customer else None,
                }
            },
        }

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{self.BASE_URL}/call",
                json=payload,
                headers=self._headers(),
            )
            if resp.status_code not in (200, 201):
                log.error("vapi_call_failed", status=resp.status_code, body=resp.text[:500])
                raise RuntimeError(f"Vapi API error {resp.status_code}: {resp.text[:200]}")
            return resp.json()

    def verify_webhook_signature(self, payload_bytes: bytes, signature_header: str) -> bool:
        if not settings.VAPI_WEBHOOK_SECRET:
            return True  # Skip verification if not configured (dev mode)
        expected = hmac.new(
            settings.VAPI_WEBHOOK_SECRET.encode(), payload_bytes, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature_header)

    async def fetch_call_details(self, vapi_call_id: str) -> Optional[dict]:
        if not settings.VAPI_API_KEY:
            return None
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(f"{self.BASE_URL}/call/{vapi_call_id}", headers=self._headers())
                if resp.status_code == 200:
                    return resp.json()
        except Exception as exc:
            log.error("vapi_fetch_failed", error=str(exc))
        return None

    async def fetch_transcript(self, vapi_call_id: str) -> Optional[str]:
        details = await self.fetch_call_details(vapi_call_id)
        if details:
            # Vapi may store transcript as a list of {role, message} or as plain text
            transcript = details.get("transcript") or details.get("transcriptText")
            if isinstance(transcript, list):
                return "\n".join(f"{t.get('role','?')}: {t.get('message','')}" for t in transcript)
            return transcript
        return None


vapi_service = VapiService()
