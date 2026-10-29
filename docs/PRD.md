# Product Requirements Document

## 1. Vision
A multi-tenant AI receptionist platform. Organizations configure a receptionist (services, staff, hours, FAQs, tone) and embed it in their website or software to answer questions and book appointments. One shared platform; per-organization configuration and knowledge. **Not** a separate model per business.

## 2. Target customers
Appointment-based businesses: salons, clinics, consultants, coaching centers. The platform is configurable, not hardcoded per industry.

## 3. Capabilities
- **AI receptionist** answering from approved business information only.
- **Automated booking:** check availability, choose service/staff, book, reschedule, cancel under business policy, receive confirmations.
- **Channels:** website chat widget first; phone-call voice for clinics in India next (Phase 5B in the development plan); later email, SMS, WhatsApp.
- **Integration:** embeddable widget, public API, signed webhooks, calendar/CRM adapters.
- **Operations:** dashboard, calendar, conversation inbox, analytics, billing.

## 4. Roles
| Role | Scope |
|---|---|
| Platform super admin | Organizations, subscriptions, providers, usage, platform audit, suspension |
| Organization owner | Everything in the org, including billing |
| Organization admin | Configuration, team, knowledge, integrations |
| Receptionist manager | Appointments, escalations, assigned calendars |
| Staff member | Own calendar and permitted data |
| Customer / visitor | Ask questions, view slots, book, manage own appointments via verified access |

Every org-owned record carries a tenant id; changing an ID in a request must never expose another tenant's data.

## 5. Functional requirements
Grouped as in [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md#requirements-checklist-from-prd) (46 items across 10 areas):
1. Authentication & onboarding
2. Receptionist configuration (draft, test, publish, pause, version)
3. Knowledge base & AI (grounded, tenant-isolated retrieval)
4. Services, staff, calendars
5. Appointment engine
6. Conversations & channels
7. Notifications & automation
8. Integrations & developer platform
9. Dashboard, analytics, billing
10. Production readiness

## 6. Key behavioral rules
- The AI must never invent slots, prices, booking IDs, or claim success without a successful backend result.
- Consequential actions (book, reschedule, cancel) require customer confirmation and verification.
- Entitlements are enforced in the backend, never only by hiding UI.
- Missing knowledge → safe fallback or human handoff, not a guess.

## 7. Non-functional requirements
- Tenant isolation, security, privacy (see [SECURITY.md](SECURITY.md)).
- Correctness under concurrency for bookings.
- Timezone correctness (IANA zones; store UTC).
- Accessible, responsive UI.
- Observable: structured logs, metrics, error tracking.
- Provider-agnostic adapters with mocks for dev/test.

## 8. Out of scope for the first release
WhatsApp, large integrations catalogue, industry-specific workflows, advanced animations.

## 9. MVP definition
One working receptionist for an organization with several services and staff, functioning booking engine, web chat widget, and confirmation emails — built multi-tenant from day one.

**First-release journey:** an organization registers → configures receptionist → adds services and staff availability → publishes widget → customer asks a question → checks real availability → confirms → valid appointment created → confirmation sent.

## 10. MVP acceptance
See the 12-item checklist in [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md#mvp-acceptance-pilot-readiness--0--12).

## 11. Open questions
- Target regions and applicable data-protection regimes (affects consent, retention, voice recording).
- Pricing model and plan entitlements.
- Initial provider selections (LLM, embeddings, email, billing).
- Customer identity verification method for self-service reschedule/cancel (signed link vs OTP).
