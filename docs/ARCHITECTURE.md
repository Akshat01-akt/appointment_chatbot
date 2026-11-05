# Architecture

> The full list of technologies and what each one does (AI chat, voice agent, backend, web, mobile) is in [TECH_STACK.md](TECH_STACK.md).

## 1. Style
Modular monolith (FastAPI) with a separate Next.js frontend and background workers. Split into services only when scale demands it.

## 2. Stack
| Layer | Choice |
|---|---|
| Frontend | Next.js (App Router), TypeScript strict, Tailwind, shadcn/ui, React Hook Form + Zod, TanStack Query |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x async, Alembic |
| Data | PostgreSQL (+ pgvector), Redis |
| Jobs | ARQ or Celery (decision pending) |
| AI | Provider-agnostic LLM + embedding adapters, tool calling |
| Storage | S3-compatible object storage |
| Tests | pytest, HTTPX, Playwright |
| Deploy | Docker, CI/CD |

## 3. System diagram
```
Next.js dashboard · Chat widget · Public booking page
                    │  HTTPS
              FastAPI application
   auth · tenant context · REST · validation · rate limiting
        │               │                 │
 AI orchestration   Booking engine   Integrations/adapters
 (LLM, retrieval,   (availability,   (email/SMS, calendar,
  controlled tools)  transactions)    billing, telephony)
        └───────┬───────┘
          PostgreSQL            Redis + workers
   (tenant data, audit)   (queues, reminders, retries)
```
**The backend owns business rules and data. The AI proposes actions; the backend authorizes, validates, and executes them.**

## 4. Backend layering
| Layer | Responsibility |
|---|---|
| `api/v1/endpoints` | HTTP handling, request/response validation |
| `dependencies` | DB session, authentication, tenant context, permissions |
| `schemas` | Pydantic I/O models |
| `models` | SQLAlchemy persistence |
| `repositories` | Queries; **enforce tenant scoping** |
| `services` | Domain rules |
| `use_cases` | Multi-step workflows |
| `ai/` | providers, prompts, tools, retrieval, orchestration |
| `integrations/` | calendars, messaging, telephony, billing adapters |
| `workers` | notifications, document processing, retries |

Avoid giant files, circular imports, duplicated rules, and untyped dicts.

## 5. Multi-tenancy
- Tenant id on every org-owned table (including child rows and knowledge chunks).
- Tenant context resolved once per request from the authenticated membership (or public widget id) and passed explicitly to repositories.
- Same enforcement in AI tools, background jobs, and retrieval.
- Postgres RLS as defense in depth, not a substitute.

## 6. Booking engine
- Backend is authoritative for availability and status.
- Local recurring hours → candidate slots in org/location timezone → persisted as UTC.
- Exclusion constraint on `(staff_id, tstzrange(start,end))` for active appointments prevents overlaps.
- Idempotency keys on create/reschedule/cancel; transactional booking; handle stale availability by re-validating at commit.
- Staff auto-assignment when customer has no preference must be conflict-safe.

## 7. AI conversation workflow
1. Validate request, rate limit, session, organization/widget id.
2. Load the published receptionist config.
3. Retrieve org-scoped knowledge (treated as untrusted data).
4. Determine intent and missing details.
5. Offer only tools allowed in context.
6. Validate tool arguments with typed schemas.
7. Execute through authorized backend services.
8. Return the real tool result to the model.
9. Compose the reply.
10. Persist messages and audit events.

Tools (added only when the workflow exists and is tested): `search_business_knowledge`, `list_services`, `get_business_hours`, `check_availability`, `create_appointment`, `get_customer_appointments`, `reschedule_appointment`, `cancel_appointment`, `request_human_handoff`.

Limits: bounded tool-call iterations, timeouts, token caps, safe fallback on provider failure. Confirmation required before any consequential commit.

## 8. Provider adapters
Interfaces for LLM, embeddings, email, SMS/messaging, voice, calendar, billing, storage. Each has a mock for local/test use. Selection via validated config. A live integration is "done" only when its real adapter is implemented and tested.

## 9. Frontend
Feature-oriented folders; typed client generated from OpenAPI; thin BFF routes only if needed; no privileged secrets in client env; auth guards on dashboard routes. Widget is a separate small bundle using only a public widget id.

## 10. Repository layout (target)
```
ai_receptionist/
├── apps/web/                 # Next.js
├── services/api/             # FastAPI (app/, alembic/, tests/)
├── packages/widget/          # embeddable widget
├── packages/shared-types/    # optional generated types
├── infrastructure/           # docker, nginx, scripts
├── docs/
├── docker-compose.yml
├── .github/workflows/
├── CLAUDE.md  AGENTS.md  README.md
└── apps/mobile/              # Flutter: one app, patient side (lib/app) and clinic staff side (lib/staff), chosen on a welcome screen (lib/entry), GetX
```
Create structure incrementally, not all at once.

## 11. Observability
Structured JSON logs with request/tenant ids (redacted), `/health` and `/ready`, metrics, tracing, error reporting.

## 12. Decision log
| Date | Decision | Status |
|---|---|---|
| 2026-10-24 | Modular monolith, FastAPI + Next.js + Postgres | Proposed |
| 2026-10-24 | Worker: ARQ | Decided |
| 2026-10-24 | AI: the model proposes, the backend disposes. Tools are server-bound to one organization and conversation; consequential actions are two-step (`prepare_*` then `confirm_pending_action` after a later customer message) and reuse `AppointmentService` with customer-actor rules. Provider adapters sit behind `LLMProvider`/`EmbeddingProvider`; Anthropic adapter is default-ready (`claude-opus-5-5`, effort low, server-side refusal fallback) but unverified live. | Decided |
| 2026-10-24 | Booking integrity: Postgres exclusion constraint is the authority; advisory locks (idempotency key, then staff ids sorted) serialise competing bookings and avoid deadlocks; availability is re-checked under the lock. Found by a concurrency test that deadlocked ~1 in 3 runs before the locks. | Decided |
| 2026-10-24 | Availability engine is pure functions (`app/services/availability.py`), loaded and called by `AvailabilityService`; the same engine will serve the public widget and AI tools. | Decided |
| 2026-10-24 | Web talks to the API through a same-origin Next.js rewrite (`/api/v1/*`), so the session cookie is first-party and no CORS is needed. `src/proxy.ts` only does an optimistic cookie check; the API is the authority. | Decided |
| 2026-10-24 | Web: Next 16 App Router; plain Tailwind components now, adopt shadcn/ui/Radix when interactive primitives (dialogs, menus) are needed | Decided |
| 2026-10-24 | Auth: server-side sessions (opaque token in httpOnly SameSite=Lax cookie, SHA-256 hash stored, sliding 14-day expiry) + Origin check for CSRF. No JWT/refresh. Revocable on logout and password reset. | Decided |
