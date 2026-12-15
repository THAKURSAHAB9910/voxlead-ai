# VoxLead AI — Voice-First Intelligent CRM

[![CI](https://github.com/THAKURSAHAB9910/voxlead-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/THAKURSAHAB9910/voxlead-ai/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Live_Demo-voxlead--ai--peach.vercel.app-10b981?style=for-the-badge&logo=vercel)](https://voxlead-ai-peach.vercel.app)

> **VoxLead AI** is an enterprise-minded, multi-tenant AI-powered outbound sales calling CRM designed for high-conversion sales teams (real estate agencies, educational institutes, clinics, salons, and service providers).

---

## 🌐 Live Application & Demo Links

- **Production URL**: [https://voxlead-ai-peach.vercel.app](https://voxlead-ai-peach.vercel.app)
- **Sign In / 1-Click Demo**: [https://voxlead-ai-peach.vercel.app/login](https://voxlead-ai-peach.vercel.app/login)
- **Live Voice Agent (English / Hindi / Punjabi)**: [https://voxlead-ai-peach.vercel.app/voice-agent](https://voxlead-ai-peach.vercel.app/voice-agent)
- **API Health Endpoint**: [https://voxlead-ai-peach.vercel.app/api/v1/health](https://voxlead-ai-peach.vercel.app/api/v1/health)

---

## 1. System Architecture

```
                                  ┌────────────────────────┐
                                  │   React 18 Dashboard   │
                                  │ (TypeScript + Vite UI) │
                                  └───────────┬────────────┘
                                              │ REST (JWT)
                                              ▼
                                  ┌────────────────────────┐
                                  │    FastAPI Backend     │
                                  │ (Async Python 3.12/14) │
                                  └─┬─────────┬──────────┬─┘
                                    │         │          │
                 ┌──────────────────┘         │          └──────────────────┐
                 ▼                            ▼                             ▼
       ┌──────────────────┐         ┌──────────────────┐          ┌──────────────────┐
       │    PostgreSQL    │         │     ChromaDB     │          │     Vapi.ai      │
       │ Multi-Tenant CRM │         │ Multi-Tenant RAG │          │ Outbound Voice   │
       │  (Async Engine)  │         │  Vector Storage  │          │ Telephony & Tools│
       └──────────────────┘         └──────────────────┘          └──────────────────┘
                 │                                                          │
                 │                                                          │ Webhooks
                 └──────────────────────────────────────────────────────────┘
```

---

## 2. Database Entity-Relationship (ER) Model

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ USERS : "has"
    ORGANIZATIONS ||--o{ BUSINESS_SETTINGS : "configures"
    ORGANIZATIONS ||--o{ CUSTOMERS : "owns"
    ORGANIZATIONS ||--o{ LEADS : "manages"
    ORGANIZATIONS ||--o{ CAMPAIGNS : "runs"
    ORGANIZATIONS ||--o{ DOCUMENTS : "indexes"
    ORGANIZATIONS ||--o{ CALLS : "executes"
    ORGANIZATIONS ||--o{ FOLLOW_UPS : "tracks"
    ORGANIZATIONS ||--o{ AUDIT_LOGS : "logs"

    CUSTOMERS ||--o{ LEADS : "associated_with"
    LEADS ||--o{ CALLS : "contacted_by"
    LEADS ||--o{ FOLLOW_UPS : "scheduled_for"
    LEADS ||--o{ CAMPAIGN_LEADS : "enrolled_in"
    CAMPAIGNS ||--o{ CAMPAIGN_LEADS : "targets"

    CALLS ||--o| CALL_TRANSCRIPTS : "contains"
    CALLS ||--o| CALL_SUMMARIES : "evaluated_by"
    CALLS ||--o{ FOLLOW_UPS : "generates"

    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : "chunked_into"
```

---

## 3. Technology Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, TanStack Query v5, Recharts, Lucide Icons, React Hot Toast
- **Backend**: FastAPI 0.115, Pydantic v2, SQLAlchemy 2.0 (asyncio + asyncpg), Alembic, SlowAPI
- **Database**: PostgreSQL 16
- **Voice & Telephony**: Vapi.ai (Outbound dialing, webhooks, dynamic assistant, function tools)
- **AI & RAG**: OpenAI GPT-4o-mini, text-embedding-3-small, ChromaDB vector store
- **Infrastructure**: Docker, Docker Compose, Redis, Structlog

---

## 4. Quick Start & Setup

### Prerequisites
- Docker & Docker Compose **or** Python 3.12+ and Node.js 20+

### Option A: Docker Compose (Recommended)

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Configure your API keys in `.env` (`OPENAI_API_KEY`, `VAPI_API_KEY`, `VAPI_PHONE_NUMBER_ID`, `VAPI_WEBHOOK_SECRET`).
3. Run the complete cluster:
   ```bash
   docker compose up --build
   ```
4. Access:
   - **Web UI**: http://localhost:3000
   - **Backend API**: http://localhost:8000
   - **API Documentation (Swagger UI)**: http://localhost:8000/api/docs
   - **ChromaDB**: http://localhost:8001

---

### Option B: Local Development

#### Backend Setup
```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

#### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

---

## 5. Signature End-to-End Demo Flow

The system supports the full 14-step workflow:

1. **Register**: Business registers at `/register`, generating an organization slug, admin user, and default business settings.
2. **Knowledge Upload**: Business uploads product/pricing PDFs or text files at `/knowledge`.
3. **RAG Ingestion**: Backend extracts text, sanitizes against prompt injection, chunks with 200-char overlap, generates OpenAI embeddings, and stores them in org-isolated ChromaDB collections.
4. **Interactive RAG Verification**: Test instant retrieval on the Knowledge page to verify grounded answers without hallucination.
5. **Lead Creation & Consent**: Add a lead with `consent_given=True` and normalized phone number (E.164).
6. **Initiate Outbound Call**: Click "Trigger AI Call" from the Lead Detail page (`POST /api/v1/calls/outbound`).
7. **Dynamic Vapi Assistant**: Backend builds personalized system prompts, company context, campaign script, and registers server tools (`search_knowledge_base`, `qualify_lead`, `schedule_followup`, `update_lead_status`).
8. **Live AI Sales Conversation**: Vapi executes the outbound call in English or Hindi.
9. **Knowledge Lookup during Call**: When the customer asks about pricing, Vapi invokes the `search_knowledge_base` webhook tool to retrieve exact answers from ChromaDB.
10. **Signal Extraction**: Assistant collects interest level, confirmed budget, requirements, and purchase timeline.
11. **Webhook Processing**: Vapi sends `call-ended` and `transcript` webhooks (verified with HMAC-SHA256 signature and deduplicated via idempotency keys).
12. **AI Lead Scoring**: Post-call analyzer computes a transparent score (0–100) with detailed explanation factors.
13. **Auto Follow-up**: If follow-up was recommended, a task is automatically scheduled.
14. **Dashboard Reflection**: All metrics on `/dashboard` and `/analytics` update in real-time from PostgreSQL.

---

## 6. Implementation Status Matrix

| Module | Status | Notes |
|---|---|---|
| **Multi-Tenant Auth** | ✅ Fully Implemented & Tested | JWT access/refresh tokens, tenant data isolation, bcrypt hashing |
| **CRM Leads & Customers** | ✅ Fully Implemented & Tested | CRUD, CSV import/export, E.164 phone normalization, audit logging |
| **RAG Knowledge Engine** | ✅ Fully Implemented & Tested | PDF/TXT extraction, injection sanitization, ChromaDB tenant isolation, fallback |
| **Lead Scoring Engine** | ✅ Fully Implemented & Tested | Explainable formula based on intent, budget, timeline, objections |
| **Campaign Management** | ✅ Fully Implemented & Tested | Daily call limits, calling windows, lead batch assignment, launch/pause |
| **Follow-up Management** | ✅ Fully Implemented & Tested | Priority queues, overdue tracking, lead linkage |
| **Call Intelligence** | ✅ Fully Implemented & Tested | Transcripts, sentiment labels, summaries, objection tracking |
| **Analytics Dashboard** | ✅ Fully Implemented & Tested | Real PostgreSQL queries, conversion funnel, 7-day volume trends |
| **React Frontend** | ✅ Fully Implemented | 12 interactive pages with complete API wiring and Tailwind styling |
| **Vapi Webhook Handling** | ✅ Fully Implemented & Tested | HMAC-SHA256 verification, idempotent event processing, tool execution |
| **Live Telephony Dialing** | ⏳ Awaiting Vapi Credentials | Ready to place live audio calls once `VAPI_API_KEY` & phone ID are added to `.env` |

---

## 7. Automated Test Suite

Run unit and integration tests with Pytest:
```bash
python -m pytest backend/tests -v
```

Tests verify:
- Password hashing & JWT token verification
- Dynamic Vapi assistant configuration generation
- CSV parser validation & duplicate handling
- Prompt injection protection & text cleaning
- RAG chunking & unsupported answer fallback
- Lead scoring formula & explanation accuracy
- Webhook HMAC signature verification
- Phone number normalization (E.164) & validation
