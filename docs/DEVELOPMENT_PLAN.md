# Development Plan & Progress Tracker

_Last updated: 2026-10-31_ (specialty masters, doctor specialty, Maya routing, Talk-or-Type page and dashboard specialty setup built on `clinic-roles-access` and gated except the manual Chrome voice pass; 460 backend and 41 browser tests pass; RLS and audit log paused)

_Previously: 2026-10-30_ (clinic roles and branches built on branch `clinic-roles-access`, backend tests pass; web, browser and security checks for it still to do; CI unrun)

## Current state
- The **Flutter clinic staff app v1** and the **patient app v1** live in `apps/mobile` (two entry points, `lib/main_staff.dart` and `lib/main.dart`, built as two Android flavors, `staff` and `patient`). The staff app has log in/register/forgot/reset/verify email/join by invitation/choose clinic, role-based screens (Overview, Calendar, Inbox, Calls, Services, Staff, Receptionist, Knowledge, Settings) and permission checks mirrored from the backend. Both: analyzed, 273 tests, build debug APKs, and the main flows were run by hand on one real Android phone (see TESTING.md); QR camera scan, iOS and most staff screens are not yet tried on a device. The staff app's mail settings, email templates, file upload and member branch access, push notifications and iOS are not built. Earlier note on the patient app: the **Flutter patient app v1** lives in `apps/mobile` (GetX: `modules/<feature>/{bindings,controllers,views}`, `data/models`, `services`), separate from the website in `apps/web`. Built 2026-11-04 without voice; analyzed, unit/widget tested (77) and builds a debug APK, but **not yet run on a device**. The clinic (staff) app, push notifications and voice are not started.
- Phase 1 backend foundation exists in `services/api` (see Phase 1). No web app, domain tables, or business features yet.
- The source plan's checklist showed 5/46 items ticked (auth, dashboard overview, confirmations); none are present in this repo, so they are tracked as not started here.

## Open decisions (resolve in Phase 1)
- [x] **Flutter scaffold:** kept, moved to `apps/mobile` (separate from the website in `apps/web`); the patient app v1 is built there (GetX, existing API as-is, patient first, no voice).
- [x] Git: repository initialised; nothing committed yet.
- [x] Worker system: **ARQ** chosen in Phase 1 (async, Redis-only); revisit if scheduling needs outgrow it.
- [ ] Auth design: httpOnly cookie sessions vs access/refresh tokens.
- [ ] Initial LLM, embedding, email providers (behind adapters; mocks first).

## Guiding rules
1. Backend owns business rules and data; the AI only proposes actions via validated tools.
2. Tenant isolation and the booking engine come before voice, integrations catalogue, or polish.
3. One vertical slice at a time: implement → test → document → checkpoint.
4. Mock adapters for providers until credentials exist; mark live integrations "pending".

## Phase completion gate (mandatory)
When all modules of a phase are done, before calling the phase complete:
1. Run the whole suite: unit, API, integration and security tests, `ruff`, `mypy`, migration up/down/drift, web lint/types/build. Repeat concurrency-sensitive tests several times.
2. Run the **attacker-perspective review** in [SECURITY.md](SECURITY.md#phase-security-gate-mandatory-after-every-phase) (authentication, authorization, input, business-logic abuse, AI, infrastructure, dependencies). Every finding gets a failing test, then a fix.
3. Exercise the phase's main flows in a browser against the live stack.
4. Log results in `TESTING.md` and findings/residual risks in the SECURITY.md review log; update the status tables here.

Phases 1, 2, 3 and 5 had their first gate on 2026-10-24 (8 findings fixed). Phase 4 (web) is covered as far as it is built.

## Module completion protocol (mandatory)
After developing **every module** (e.g. auth, services, staff, availability, appointments, knowledge base, each AI tool, widget, webhooks), do all of the following before starting the next module:

1. **Test the module**
   - Write and run its unit, integration, and API tests, plus security/tenant-isolation tests where relevant.
   - Run lint, type check, and migration check.
   - Fix failures; do not skip or disable tests without a recorded justification.
2. **Record test evidence** in [TESTING.md](TESTING.md) results log (date, module, suite, actual result).
3. **Update status tracking** in this file:
   - Tick the matching phase items and requirements checklist items, update the progress counters.
   - Add a row to the Module status table and the Change log.
4. **Update affected docs**: API_SPECIFICATION, DATABASE_SCHEMA (+ migration log), SECURITY, ARCHITECTURE decision log, `.env.example`.
5. **Record known limitations** and outstanding issues for the module.

A module is `[x]` only when its tests have actually been run and passed. Otherwise leave it `[~]` and note what is failing.

### Module status
| Module | Phase | Status | Tests run | Last updated | Notes |
|---|---|---|---|---|---|
| Project setup (backend) | 1 | Done (CI unrun) | 7 passed; ruff, mypy clean | 2026-10-24 | Web app skeleton deferred to Phase 4 |
| Auth & sessions | 2 | Done (backend) | 53 passed (suite), ruff, mypy clean; Docker smoke test | 2026-10-24 | No audit log, no 2FA, no per-account lockout (IP rate limit only); duplicate-email register reveals the email exists (accepted tradeoff) |
| Organizations & memberships | 2 | Done (backend) | covered in same suite | 2026-10-24 | Invite/accept, roles, org update. No role changes/removal, no extra-org creation |
| Tenant isolation | 2 | Done (app layer) | 8 isolation + 10 RBAC/invitation + 4 CSRF tests | 2026-10-24 | Postgres RLS not added yet |
| Services | 3 | Done | api tests; wired UI checked in browser | 2026-10-24 | No location scoping |
| Staff & schedules | 3 | Done | api + isolation tests; browser | 2026-10-24 | Breaks are gaps between intervals; time off is per staff (no org-wide holidays) |
| Availability engine | 3 | Done | 14 unit tests (DST, breaks, buffers, lead time, horizon) | 2026-10-24 | 15-minute slot grid is fixed |
| Appointments | 3 | Done (staff-side) | 98-test suite incl. concurrency x25 runs, policy, idempotency, isolation | 2026-10-24 | No holds/expiry, no booking limits, no public endpoints yet |
| Dashboard UI | 4 | In progress | lint, tsc, build pass; manual browser E2E against the live API (see TESTING.md); **no automated UI tests yet** | 2026-10-24 | Auth, Settings, Overview, Services, Staff, Calendar wired to real API; only Conversations is demo data; one active organization only (first membership), no switcher; no shadcn/ui |
| LLM/embedding adapters | 5 | Done (live untested) | 7 adapter tests incl. real SDK over mocked transport | 2026-10-24 | No live Claude run yet; embeddings are lexical hashing for dev |
| Knowledge base | 5 | Done | 12 tests incl. cross-tenant retrieval; browser | 2026-10-24 | txt/md only; indexed inline, not by worker |
| AI tools & orchestration | 5 | Done (scripted LLM) | ~19 chat tests + isolation tests, 12 clean repeat runs | 2026-10-24 | Behaviour with a real model unverified |
| Conversations & handoff | 5 | Done (staff side + public API) | chat, inbox, handoff tests; browser | 2026-10-24 | Widget UI is Phase 6; staff see new messages by polling |
| Clinic roles | 2 | Done (backend, tests only) | 181 passed (full suite), ruff, mypy clean, alembic check | 2026-10-27 | Migration 0006 replaces the old roles. No browser check, no security review of the new RBAC, web UI not updated/verified, downgrade not tested |
| Branches | 3 | Done (backend, tests only) | same run | 2026-10-27 | Migration 0007: location contact/active fields, staff and membership branch assignment. Same unverified items as above |
| Doctor link, receptionist grants, access scope | 2/3 | Done (backend, tests only) | same run | 2026-10-27 | Migration 0008: doctor login link, receptionist grants, access scope in tenant context |
| Roles & branches: access scope, member access API and Settings screen | 2/3 | Done (browser: owner, receptionist grant) | 194 backend passed (13 new); web lint, tsc; browser | 2026-10-28 | Scope enforced on staff, hours, time off, appointments, availability and locations; endpoints `PUT /organizations/me/members/{id}/role` and `/access`; invites limited to roles the inviter may assign. Limits below |
| Branch-aware availability & appointments | 3 | Done (backend, tests only) | same run | 2026-10-27 | Migration 0009. Concurrency tests were not repeated on this branch |
| Patient portal: sign-in, public booking API, one visit per day, emails, call-back, hand-off alerts | 6 | Done (backend + browser) | 263 backend passed (50 new); browser run with real OpenAI; security review done | 2026-10-29 | Migration 0010. Email code sign-in only (SMS needs a provider). Alerts: one email per conversation to owner/admin/receptionist. Limits below |
| Patient portal web (`/book/<slug>`), Ask Maya panel, theme switch | 6 | Done (browser, automated) | web lint, tsc, build; 16 Playwright tests (`npm run e2e`), complete flow on `scripts/seed_test_organization.py` | 2026-10-29 | Chrome only; embeddable widget for the clinic's own website not built (the shared link is the entry point) |
| Appointment reminders (email to patient and doctor) | 6 | Done (backend tests only) | 279 backend passed (10 new); ruff, mypy, alembic check | 2026-10-30 | Migration 0011. ARQ cron each minute: 08:00 clinic time, halfway, at start (visits within 1 h of 08:00 only get the start one). Claim row per person, so no repeats; failed send is retried for 15 min, then dropped. Limits below |
| Dashboard setup checklist and booking-link bar | 4 | Done (browser, automated) | eslint, tsc; 2 Playwright tests | 2026-10-30 | Checklist (address+phone, service, doctor, hours, publish) for owner/clinic admin; hides itself when complete. Link bar (copy, open, WhatsApp) for every role |
| Clinic mail accounts (Settings > Email) | 6 | Done (backend tests, browser for the form) | 305 backend passed (26 new); ruff, mypy, alembic check; 4 Playwright tests | 2026-10-30 | Migration 0012. Gmail/Outlook presets or a custom SMTP server; password encrypted (`SECRETS_ENCRYPTION_KEY`); test email; falls back to the platform sender on failure. Covers confirmations, reminders, sign-in codes, hand-off alerts and invitations. Limits below |
| Specialty masters (shared + private specialties, qualifications, starter services, roles list) | 6 | Done (backend + browser) | 459 backend passed (suite), ruff, mypy, `alembic check`; migrations 0013-0014 up/down/up on scratch DB; 3 Playwright specialty-setup tests | 2026-10-31 | 10 shared specialties and 14 qualifications seeded; private entries per clinic; owner/clinic admin write. Known limit: no delete control for custom entries in the UI (API has it) |
| Doctor specialty and starter services | 6 | Done (backend + browser) | same run; migration 0015 up/down/up | 2026-10-31 | `staff.specialty_id`, `staff_qualifications`; starter services copied by content (no live link). The copy endpoint returns only newly created services |
| Maya specialty routing (find_specialty, list_doctors_for_specialty, specialty_mismatch, 112, not_configured) | 6 | Done (scripted model in tests; live OpenAI walk in browser) | 459 backend passed; 3 live chat flows (rash booked, cardiologist refused, chest pain 112) | 2026-10-31 | Keyword-based, English only; the model can skip find_specialty, then nothing is enforced; next free slot is the earliest at any branch (no patient branch in chat); the 112 sentence is not saved to history on the handed-to-team path; "fainted"/"passed out" deliberately conservative; booking notes dropped while routed |
| Talk-or-Type patient page (`/book/<slug>`) | 6 | Done (browser, stubbed speech) | 16 Playwright tests (3 added for the chat window: composer pinned at the bottom, thread opens scrolled to the newest message), build ok | 2026-10-31 | Talk works in Chrome/Edge only; **real microphone speech not tested (manual pass pending)**; Talk button and intro always say "Maya" (configured receptionist name ignored) |
| Dashboard specialty setup (Staff screen: specialty, qualifications, starter services, custom entries) | 4 | Done (browser, automated) | 3 Playwright tests | 2026-10-31 | Setup checklist item for specialty |
| Demo multi-specialty clinic (`scripts/seed_multispecialty_clinic.py`) | 6 | Done | Run on the dev DB; used for the browser walk | 2026-10-31 | Dentist, dermatologist, pediatrician; no cardiologist |
| Phase gate: specialty masters and Talk-or-Type | 6 | Done except the manual Chrome voice pass | See TESTING.md and SECURITY.md (2026-10-31) | 2026-10-31 | 6 attacker tests and 2 browser tests (visitor isolation, HTML in specialty names) added, no defects found; the stray "hiii maya" message was traced and is not a leak (see TESTING.md). Postgres RLS, restricted DB role and audit log are **paused** (plan: `docs/superpowers/plans/2026-10-31-rls-and-audit-logs.md`), the next phases |
| Customisable clinic emails (Settings: branding + 3 templates; verification and password-reset **codes**) | 6 | Done (backend + browser, automated) | 537 backend passed (+52: 18 renderer, 4 sender, 16 template API, 12 code-flow auth, 4 booking-email), ruff/format/mypy clean; 3 new Playwright tests, all other specs re-run green (in batches) | 2026-11-02 | Templates are plain text with **bold**, bullets and `{{variables}}`; HTML typed by a clinic is shown as text, never run. Codes replace links for sign-up verification and password reset for now (links come later); `EmailTokenRepository.consume` and the `email_token_ttl_hours` / `password_reset_ttl_minutes` settings are kept for that. Only 3 templates: reminders, reschedule, cancel, patient sign-in code and invitation emails keep their wording. No send retries or delivery tracking; no rich-text editor; the logo is a web address (no upload) |
| Voice calls (clinics, India) | 5B | **Exotel audio stream done; listening (English) and speaking (English + Hindi) wired in; Hindi listening (IndicConformer) works on synthetic Hindi phone audio but is untested on real callers; a real Exotel call and listening to the audio are still open** | 621 backend passed, ruff/format/mypy clean, migrations 0018-0019 checked; 1 Playwright test; live WebSocket check; Indic-TTS service run by hand in Docker | 2026-11-03 | **Decisions (2026-11-02):** Exotel for telephony; faster-whisper (English) and AI4Bharat IndicConformer (Hindi) to listen; AI4Bharat Indic-TTS to speak; OpenAI stays the model; LiveKit and Ollama skipped. Exotel's Voicebot applet streams raw 16-bit PCM over a WebSocket (`/api/v1/voice/exotel/stream`, Basic auth with `EXOTEL_STREAM_KEY`/`TOKEN`), so `StreamSession` does end-pointing, speech-to-text, the existing `VoiceService`, text-to-speech and playback with barge-in. A call is a `voice` conversation answered by the same assistant and tools as chat. Vendor sits behind `VoiceProvider` (signed webhook in, text in/out; speech-to-text and text-to-speech are the vendor's job); only the mock exists. Done: clinic phone numbers (`voice_lines`), spoken AI/recording notice (recording off by default), fixed emergency script with no model call, handoff to the front-desk number, call log with transcript and billed minutes (Calls page), limits (5 live calls per clinic, 10 calls per caller per hour, 30 turns), caller number stored only as hash + last 4 digits. **Known limits:** listening: faster-whisper is wired in (`VOICE_STT=faster_whisper`, optional `speech` extra) and works for English on synthetic test speech; Hindi on Whisper is poor, so Hindi goes to IndicConformer (`VOICE_STT=indic`, own service `services/stt`, model pinned to one revision, loader code runs only in that container; needs a Hugging Face token with the model's conditions accepted; RNNT decoding by default; tried on 2 synthetic Hindi sentences only: exact text, ~0.3-0.7 s per turn on CPU, 2.4 GiB memory, silence and noise give empty text; real callers untested); speaking: Indic-TTS runs as its own service (`services/tts`, `VOICE_TTS=indic`, English and Hindi, female voice) and returns 8 kHz phone audio, but nobody has listened to it yet, each reply is scaled to the same peak level so English and Hindi are equally loud, a reply takes ~2 s to synthesise on CPU (4-8 s the first time) so the caller waits in silence, and the service is off by default (`--profile speech`; checkpoints are 1.5 GB each, not in git); the end-pointer is Silero VAD when `VOICE_VAD=silero` (default is still the loudness one; tested on synthetic speech only); languages are English and Hindi per phone line; Exotel's way to transfer or hang up a call from the stream is unverified, so a handoff or emergency speaks the message and then closes the stream and the Exotel flow decides what happens next; the line's branch is stored but not yet used to pick the branch in the conversation; no SMS (patients get the usual email confirmation only if they give an email); no live audio, barge-in or dropped-call recovery; recording is a flag the vendor adapter must honour (nothing is recorded or stored); usage is shown, not yet billed; abuse tests with recorded audio and a real phone call are open for the phase gate |
| Widget & public booking | 6 | Not started | — | — | |
| Mobile patient app (Flutter) | 6 | Built, not run on a device | 77 tests (core, controllers, widgets), `flutter analyze` clean, debug APK builds | 2026-11-04 | Clinic code or QR, Maya chat, step booking, email-code sign-in, My appointments (cancel, reschedule), Contact. No voice, no push, no iOS build, no staff app. Uses the existing API as-is: the session is a per-clinic cookie kept by a cookie jar |
| Mobile clinic staff app (Flutter) | 6 | Built, not run on a device | 172 staff tests (252 with the patient app), `flutter analyze` clean, debug APK builds | 2026-11-04 | Auth (log in, register, forgot/reset, verify email, join by invitation, choose clinic), role-aware tabs and screens, authorization copied from `core/permissions.py`, 401 mid-use returns to log in. No mail/email-template settings, no knowledge file upload, no member access (branch/doctor link) editing, no notifications list/push, no iOS flavor |
| Notifications | 6 | Not started | — | — | |
| API keys & webhooks | 7 | Not started | — | — | |
| Calendar/CRM integrations | 7 | Not started | — | — | |
| Analytics | 8 | Not started | — | — | |
| Billing & entitlements | 8 | Not started | — | — | |
| Platform admin | 8 | Not started | — | — | |

## Phases

### Phase 1 — Foundation & setup
Milestone: repo boots locally with DB, migrations, health check.
- [x] `git init`, `.gitignore`, backend layout (`services/api`, `infrastructure`). `apps/web` and `packages/` deferred to Phase 4/6.
- [x] Docker Compose: API, PostgreSQL (+pgvector), Redis, worker, Mailpit (api/worker/db/redis verified running healthy)
- [x] FastAPI skeleton: validated config, structured JSON logging with request ids, `/health`, `/ready`
- [x] SQLAlchemy 2.x async + Alembic baseline migration (extensions `btree_gist`, `vector`); upgrade/downgrade/drift check tested
- [x] `.env.example` files, pytest harness with isolated test DB
- [~] CI workflow written (`.github/workflows/ci.yml`); **not yet run on GitHub** (no remote)
- [ ] Phase 1 checkpoint: initial git commit (awaiting your go-ahead)

### Phase 2 — Auth, organizations, tenant isolation
Milestone: secure tenant isolation.
- [x] Users, sessions, email tokens, organizations, memberships, invitations, locations models + migration `0002`
- [x] Register / login / logout, email verification, password reset (server-side sessions, so no `/auth/refresh`)
- [x] Tenant-context dependency; repository-level tenant scoping (`locations` as first tenant-owned resource)
- [ ] Postgres row-level security (defence in depth) — deferred
- [x] RBAC permission checks for all four org roles; platform admin flag exists but no platform endpoints yet
- [x] Security tests: cross-tenant access via ID/header/body manipulation, CSRF origin check, rate limiting
- [ ] Audit log writes for privileged actions — not yet implemented
- [ ] Member role change / removal, org creation for existing users — not yet implemented

### Phase 3 — Services, staff, scheduling, appointments
Milestone: bookings work without AI. **Backend done and tested; dashboard wired.**
- [x] Services (duration, buffers, price, lead time, max advance, cancellation window, active flag)
- [x] Staff, service assignment, weekly availability (split shifts = breaks), time off (UTC periods)
- [x] Timezone handling: weekly hours are organization-local, converted per date (DST-safe, unit-tested)
- [x] Availability engine (pure functions, 14 unit tests) + automatic staff assignment, least busy first
- [x] Appointment create / reschedule / cancel, status history, customers with consent timestamp
- [x] Postgres exclusion constraint against overlaps (buffers included); advisory locks; idempotency keys; concurrency tests (25 consecutive clean runs)
- [x] Policy: lead time, booking horizon, cancellation/reschedule window (enforced for customers, bypassed for staff)
- [ ] Pending/held bookings with expiry
- [ ] Per-customer booking limits
- [~] Location-specific schedules; staff-to-location assignment — branch assignment and branch-aware availability built (0007, 0009), backend tests pass; not yet verified in a browser
- [~] Link a staff login to a staff profile — doctor login link built (0008), backend tests pass; not yet verified in a browser
- [ ] Customer-facing (public) booking endpoints; the customer-actor rules are service-level only and tested there
- [ ] Audit log entries (status history exists for appointments)
- [ ] Customer de-duplication race (two simultaneous bookings with a new email can create two customer rows)

### Phase 4 — Dashboard UI
Started early (website-first) on **demo data**; screens are wired to the real API as Phase 2/3 land.
- [x] Next.js app `apps/web` (Next 16, Tailwind 4, React Hook Form + Zod + TanStack Query): landing page and dashboard shell.
- [x] **Wired to the Phase 2 API** (same-origin `/api/v1/*` rewrite to FastAPI, httpOnly cookie): register (invited users join instead of creating an org), login/logout, verify email, forgot/reset password, accept invitation, route guard (`src/proxy.ts` cookie check + API session check), verify-email banner/resend.
- [x] Settings screen on real data: business details, team list + invite, locations add/delete; read-only UI for roles without write access.
- [ ] Overview, Calendar, Services, Staff, Conversations still on **labelled demo data** (each page shows a notice) until Phase 3/5 modules exist.
- [ ] Onboarding wizard, organization settings
- [ ] Services, staff, business-hours screens
- [ ] Calendar (day/week/month) and appointment details
- [ ] Typed API client from OpenAPI

### Phase 5 — AI MVP
Milestone: AI completes a real booking. **Built and tested against a scripted LLM; not yet run against a live model.**
- [x] Provider-agnostic LLM and embedding interfaces; scripted LLM for tests, knowledge-only LLM and hashing embeddings for local dev; **Anthropic (Claude) adapter** written and tested over a mocked HTTP transport
- [ ] **Live Claude run with a real `ANTHROPIC_API_KEY`** (adapter, prompts and tool use unverified end to end), plus a real embedding provider (the hashing embedder is lexical only)
- [x] Knowledge base: FAQ, text and `.txt`/`.md` upload; chunk, embed (pgvector), index, edit + re-index, delete, status tracking
- [x] Tenant-filtered retrieval (every query filters by organization); safe fallback when nothing relevant is found
- [x] Ten typed tools (knowledge, services, hours, availability, customer appointments, prepare booking/reschedule/cancel, confirm, handoff); invalid arguments, unknown tools and cross-tenant ids refused
- [x] Confirmation before commit: `prepare_*` stages an action; `confirm_pending_action` works only after a later customer message, runs the real appointment service with customer rules, and returns the real outcome
- [x] Bounded tool rounds (6), timeouts, token cap, per-conversation lock (409 if a reply is in progress), safe fallback + handoff on provider failure, refusal, or loop exhaustion
- [x] Conversation + message persistence, staff inbox (reply, resolve, hand back), visitor history by secret token, receptionist config with draft/publish/pause, staff preview chat
- [x] Prompt-injection hardening and tests: reference text escaped and fenced, rules state it is data; unauthorized tool calls refused server-side
- [ ] PDF/Word parsing; background (worker) indexing
- [ ] Customer identity verification (customers can only manage appointments made in their own conversation)
- [ ] Confirmation email after an AI booking (Phase 6)
- [ ] Per-tenant AI usage metering and quotas (Phase 8)
- [ ] Audit log entries for AI actions (tool trace is stored on each assistant message)

### Phase 5B — Voice calls for clinics (India)
Moved up from Phase 9 on 2026-10-28. Patients phone a clinic number and the assistant answers, using the same booking tools, branch and doctor rules as text chat. Starts on a mock voice adapter; a live telephony provider is "done" only when its real adapter is implemented and tested.
- [x] Decide providers (behind adapters): Exotel; faster-whisper + IndicConformer (listen); Indic-TTS (speak); English and Hindi per phone line
- [x] Voice adapter interface and mock; per-clinic phone number mapped to organization (branch stored, not yet applied)
- [~] Call session handling: signed webhook, Exotel audio stream, end-pointing, barge-in, turn limit, call timeout and dropped-socket handling done; English listening (faster-whisper) and English + Hindi speaking (Indic-TTS) wired in; Hindi listening tested on real callers, a real Exotel call still open
- [x] Same tool layer as chat (availability, book, reschedule, cancel) via the same orchestrator; spoken confirmation depends on the model's prompt (verify with a live model)
- [x] Spoken consent notice at call start; recording off unless the clinic enables it (flag only); transcripts stored like chat messages
- [x] Human handoff: transfer to the front desk, and a fixed emergency script that does not try to triage
- [~] Confirmation by SMS or email after a phone booking: email already worked; SMS through TextBee added (any booking whose patient gave a phone number and agreed to be contacted; booked, rescheduled, cancelled) and tested with a fake gateway; **on hold, waiting on the phone link**: the TextBee key is valid (checked 2026-11-03, HTTP 200) but the account has no registered device. To finish: install the TextBee app on an Android phone, Register Device (scan the QR in the dashboard) until it shows online, then `docker compose up -d --force-recreate api worker` and send one test text to your own number (direct send, then a real booking). `.env` already has `SMS_BACKEND=textbee` and the key, so nothing else needs adding
- [x] Call log in the dashboard (caller, duration, outcome, transcript); per-clinic usage shown as minutes this month
- [ ] Phase gate: abuse tests (call flooding, prompt injection by voice, caller-ID spoofing, cross-clinic access), tests with recorded audio, test call from a real phone

### Phase 6 — Customer access
- [ ] Embeddable widget (`packages/widget`) using public widget id only
- [ ] Public booking page `/book/[slug]`
- [x] Mobile patient app v1 in `apps/mobile` (Flutter, GetX; no voice, no push; not yet run on a device)
- [x] Mobile clinic staff app v1 in `apps/mobile` (Flutter, GetX; see Module status; not yet run on a device)
- [ ] Email confirmations; reminders; retries and dead-letter handling

### Phase 7 — Integrations
- [ ] API keys (hashed, scoped, rotatable, revocable)
- [ ] Signed webhooks, retry policy, delivery logs
- [ ] Calendar sync and CRM adapters; integration health checks

### Phase 8 — Analytics & commercial
- [ ] Analytics overview and usage
- [ ] Subscriptions, entitlements, quotas enforced in backend
- [ ] Billing provider + webhooks
- [ ] Platform super-admin console

### Phase 9 — Optional channels
- [ ] SMS / WhatsApp adapters (after text workflow is stable); voice moved to Phase 5B

### Phase 10 — Hardening & release
- [ ] Security review, load testing, E2E (Playwright)
- [ ] Backups/restore drill, monitoring, deployment docs
- [ ] Accessibility and responsive audit

## Requirements checklist (from PRD)
Progress: **15 / 46** (backend only for the three auth items; web screens not yet wired)

**1. Authentication & onboarding**
- [x] Register, log in/out, email verification, password reset (backend)
- [x] Create organization, invite team members (backend; organization created at registration)
- [x] RBAC and session management (backend)
- [ ] Org-specific settings and onboarding wizard

**2. Receptionist configuration**
- [ ] Business name, industry, locations, contacts, languages
- [x] Receptionist name, tone, greeting, fallback
- [~] Booking policies per service done; configurable intents not
- [x] Preview/test before publishing

**3. Knowledge base & AI**
- [x] FAQs, text, documents (txt/md files)
- [x] Parse, chunk, index, retrieve
- [x] Org-scoped retrieval isolation
- [~] Grounding via prompt rules + fallback/handoff; verify with a live model
- [x] Re-index edits; deletion

**4. Services, staff, calendars**
- [x] Services: duration, buffers, pricing, rules
- [~] Staff assigned to services (done) / locations (not yet)
- [x] Hours, breaks, holidays (per-staff time off), time zones
- [ ] External calendar sync

**5. Appointment engine**
- [x] Find slots; validate requests
- [x] No overlap / double-booking
- [x] Create, confirm, reschedule, cancel (staff-side)
- [~] Idempotency, retries, concurrency done; booking expiry/holds not yet
- [~] Cancellation windows and lead times done; booking limits not yet

**6. Conversations**
- [~] Public chat API with history done; embeddable widget is Phase 6
- [ ] Customer details and consent
- [x] Human handoff
- [ ] Email/SMS/WhatsApp (optional); voice calls tracked in Phase 5B
- [~] Transcripts and failure handling done; delivery status n/a until messaging channels

**7. Notifications**
- [ ] Booking confirmation/cancellation notices
- [ ] Reminders and follow-ups
- [ ] Queue retries, dead-letter
- [ ] Timezone-aware scheduling, duplicate prevention

**8. Integrations**
- [ ] Widget and public API
- [ ] Scoped API keys with rotation
- [ ] Signed webhooks, retries, logs
- [ ] Calendar/CRM/messaging adapters
- [ ] Health checks, usage limits

**9. Dashboard, analytics, billing**
- [ ] Overview of bookings/conversations/unresolved
- [ ] Appointment, staff, customer screens
- [ ] AI/channel/integration monitoring
- [ ] Plans, quotas, billing provider
- [ ] Audit logs, export controls, settings

**10. Production readiness**
- [ ] Unit, integration, API, E2E tests
- [ ] Rate limiting, validation, abuse prevention
- [ ] Logging, metrics, tracing, error reporting
- [ ] Migrations, backups, restore
- [ ] Accessibility, CI/CD, deployment docs

## MVP acceptance (pilot readiness) — 0 / 12
- [ ] Two organizations register and configure independent receptionists
- [ ] No cross-tenant access to customers, appointments, documents, integrations
- [ ] Owner adds service, staff, hours, exception
- [ ] Customer gets answer grounded in approved business info
- [ ] Receptionist offers only real, valid slots
- [ ] Concurrent bookings cannot conflict
- [ ] AI obtains confirmation before committing
- [ ] Confirmation reflects a real successful transaction
- [ ] Customer can securely reschedule/cancel
- [ ] Widget installs on external site without exposing privileged credentials
- [ ] Failed notifications/webhooks retry without duplicate bookings
- [ ] Tests, migrations, deployment docs, env config available

## Change log
| Date | Change |
|---|---|
| 2026-12-20 | Chat: later turns are told what availability was checked and what was booked in the conversation, so Maya no longer contradicts herself. Web: `Permissions-Policy` allows the microphone for the site itself (it was blocked for every page, so voice could not work). |
| 2026-11-04 | First run of both mobile apps on a real phone (Android, Wi-Fi, real stack): log in, booking, reschedule, cancel and emails all worked end to end. Fixed what only the device showed: layout overflows (stat cards, fixed-height strips, bottom sheets under the navigation bar via a shared `SheetFrame`), a Confirm button that never enabled for a patient with no saved name, cramped agenda times, and blocking network calls at startup. 273 tests. QR camera scan, the other staff screens, iOS and a release build are still untried on a device |
| 2026-11-04 | Phone apps can reach a server that is not `localhost`: `ServerService` remembers a server address (shared API client `useOrigin`), the patient app takes it from the scanned/pasted booking link and refuses `localhost` links with an explanation, the staff log in screen has a Server address field, unreachable-server messages name the address, and the website uses `NEXT_PUBLIC_SITE_URL` (documented in `apps/web/.env.example`) for the booking link and QR. Navigation in controllers no longer awaits routes that never complete. 272 mobile tests pass; not tried on a real phone yet |
| 2026-11-05 | Push notifications via Firebase Cloud Messaging. Backend: `device_tokens` (migration 0020), device endpoints for staff and patients, `FcmSender` (service-account JWT, no extra dependency), pushes on booked/moved/cancelled appointments (team and patient), handoff and call-back requests (team, now also in the bell). Web: bell with unread list and push opt-in in the dashboard, appointment alerts for patients, service worker. Mobile: `PushService`, device registration on sign-in and removal on sign-out, staff bell + Notifications screen. Docker mounts `secrets/` for the key. `httpx` moved to runtime dependencies. Off until the key and VAPID key are added. Not tried against real FCM |
| 2026-11-05 | Mobile voice conversation with Maya built on the device (`speech_to_text` + `flutter_tts`, `lib/app/modules/voice`), reached from a Talk to Maya button on the home screen and a microphone beside the chat box and in the thread header; same chat endpoint, so booking works as typed. Backend voice system (Exotel phone calls, Whisper, IndicConformer, Indic-TTS) left as is. New `docs/TECH_STACK.md` lists every technology and what it does. 293 tests, analyze clean, debug APK installed. Not tried by voice on a phone yet |
| 2026-11-05 | Mobile apps merged into one app with two entry points: a welcome screen (`lib/entry`) asks patient or clinic staff, remembers the choice, and a Switch link returns to it. One `main.dart`, one route table, Android flavors and `main_staff.dart` removed. 282 tests, analyze clean, debug APK builds. Not run on a device |
| 2026-11-04 | Mobile clinic staff app v1 (Flutter + GetX) in `apps/mobile/lib/staff`, second entry point `lib/main_staff.dart`, Android flavors `patient` and `staff` (separate package names and app names). Full auth flow, route guards (guest / signed in / in a clinic), role-aware tabs and More menu, and the backend's permission list copied into the app. Overview, Calendar (week strip, day agenda, appointment detail, reschedule, cancel, new appointment), Inbox and conversation, Calls, Services, Staff (services, specialty, weekly hours, time off), Receptionist (publish, edit, try it), Knowledge, Settings (business, team, invite, role change, locations). Shared API client gained default headers; time zone data switched to the full set (a UTC clinic was being shown in Kolkata time). 252 tests, analyze clean, both debug APKs build. Not run on a device or against the real API |
| 2026-11-04 | Mobile patient app v1 (Flutter + GetX, no voice) in `apps/mobile`: clinic code/QR, Maya chat, step-by-step booking, email-code sign-in, My appointments, Contact; animated background, tilt cards, light/dark. 77 tests, `flutter analyze` clean, debug APK builds. Not run on a device. Web: animated 3D-style pass over marketing, dashboard, auth and patient pages (motion, cursor light, tilt cards, theme circular reveal); lint/tsc clean, browser-checked with a mocked API only, e2e suite not re-run |
| 2026-11-02 | Customisable clinic emails: migration 0017 (`organization_email_settings`, `email_templates`, `email_tokens.attempts`), Settings > Email templates (branding, 3 templates, variable chips, live preview, test email, reset to default), per-clinic wording and sender name applied to verification, password-reset and appointment-confirmation emails (HTML + plain text). Sign-up verification and password reset now use a 6-digit code (hashed, 15 min, 5 tries, new code replaces the old); the verify-email and reset-password pages take the code. Found while testing mail on real Gmail: the running API image was older than the staff-notification commit, so staff alerts never went out; rebuilt and migrated (0016, 0017). 537 backend tests; the full Playwright suite passes when run in batches. Known limits: see the module row. |
| 2026-11-02 | Voice calls on a mock adapter: migration 0018 (`voice_lines`, `voice_calls`), `VoiceProvider` + mock, `/voice/webhook` (signed), `/voice/lines`, `/voice/calls`, Calls page in the dashboard; `VOICE_WEBHOOK_SECRET` and four `VOICE_*` limits added. 552 backend tests. Known limits: see the module row. |
| 2026-11-02 | Exotel audio streaming for voice: migration 0019 (`voice_lines.language`), `/voice/exotel/stream` WebSocket, `StreamSession`, pure-Python audio end-pointing, speech-to-text / text-to-speech interfaces with fakes, language per phone line (English/Hindi); `EXOTEL_STREAM_KEY`, `EXOTEL_STREAM_TOKEN`, `VOICE_MAX_CALL_SECONDS`, `VOICE_STT`, `VOICE_TTS` added. 577 backend tests. Known limits: see the module row. |
| 2026-11-03 | Silero VAD for end-pointing: `telephony/vad.py` (`SileroEndpointer`, `make_endpointer`), model `silero_vad.onnx` v6.2.3 kept in `telephony/models/` (MIT, hash in its README), `Endpointer` now has a `_voiced` hook and `frame_ms`, `VOICE_VAD` energy|silero (default energy; falls back to energy if the detector cannot load), package-data entry for the model. 636 backend tests. Known limits: see TESTING.md. |
| 2026-11-03 | Booking texts: `integrations/messaging/sms.py` (TextBee sender, in-memory sender, `normalize_phone`, Redis daily/monthly allowance), `_notify_sms` beside the email in `notifications.py`, `SMS_BACKEND`, `TEXTBEE_API_KEY`, `TEXTBEE_DEVICE_ID`, `TEXTBEE_BASE_URL`, `SMS_DAILY_LIMIT`, `SMS_MONTHLY_LIMIT`. 621 backend tests. Known limits: not sent through a real TextBee yet; the text names the clinic, time and reference only (no doctor or treatment, by design); reminders (`reminders.py`) are not texted; one shared allowance for all clinics; the gateway phone must be online; Indian numbers only get +91 when written without a country code. |
| 2026-11-03 | Hindi listening code: `services/stt` (Dockerfile, FastAPI wrapper, pinned model revision), `IndicSTT` adapter, `LanguageSTT` router, compose `stt` service (profile `speech`, `stt_models` volume), `VOICE_STT=indic`, `HF_TOKEN`, `STT_SERVICE_URL`, `STT_TIMEOUT_SECONDS`. 597 backend tests. Run on the real model with a token: works on synthetic Hindi phone audio (see TESTING.md). |
| 2026-11-03 | Indic-TTS added as the speaking engine: `services/tts` (Dockerfile, FastAPI wrapper), `IndicTTS` adapter with cache, compose `tts` service under profile `speech`, `VOICE_TTS=indic`, `TTS_SERVICE_URL`, `TTS_TIMEOUT_SECONDS`. English checkpoint added alongside Hindi; replies are peak-normalised so both voices are equally loud. 593 backend tests. Known limits: see the module row. |
| 2026-11-02 | faster-whisper added as the English listening engine (`app/integrations/speech/whisper.py`, `speech` extra, `VOICE_STT=faster_whisper`, `WHISPER_MODEL`, `WHISPER_DEVICE`, `WHISPER_COMPUTE_TYPE`); tried by hand on synthetic English and Hindi phone audio. 582 backend tests. |
| 2026-10-31 | Specialty masters and Talk-or-Type phase finished and gated: migrations 0013-0015 (shared + private specialties, qualifications, starter services, doctor specialty), Maya routing with 112 and not-treated replies, dashboard setup screens, `/book/<slug>` Talk-or-Type page, demo `seed_multispecialty_clinic.py`. 459 backend tests (5 new security), 36 Playwright tests, lint/tsc/build clean. Attacker review found no defects. Known limits: keyword, English-only routing; Talk is Chrome/Edge only and real voice is untested (manual pass pending); the model can skip find_specialty; next free slot ignores branch; no delete control for custom entries in the UI; starter-services returns only new services; Talk label hard-coded "Maya"; 112 line not saved to history on the hand-off path. Also: the full Playwright suite must be run in batches a minute apart (auth rate limit); api/worker must be rebuilt with `SMTP_HOST=mailpit SMTP_PORT=1025 SMTP_USERNAME= SMTP_PASSWORD= SMTP_SECURITY=none docker compose up -d --build api worker` because the root `.env` points at a real mail provider. Talk page is now a chat window (composer pinned, thread opens at the newest message; commits 54e4d24, 8c40b19). Next: the paused RLS / restricted DB role / audit-log plan, then the widget and voice phases. |
| 2026-10-28 | Voice calls for clinics in India moved up from Phase 9 to a new Phase 5B (before the widget). Plan only, no code. Provider, language and legal questions are open. |
| 2026-10-24 | Initial docs created; no implementation started. |
| 2026-10-27 | Dashboard motion pass: calm backdrop, route transition, nav indicator, loading spinner, staggered overview, focus and row-hover states (reduced-motion respected). Build, lint, tsc pass; browser-checked at desktop and phone widths. |
| 2026-10-27 | Website restyle: light mint theme, dark ink buttons (`--btn` tokens), animated `Backdrop` on marketing and auth pages, hero entrance and scroll reveal, button/card hover motion, reduced-motion respected. Dashboard picks up the new colours. Build, lint, tsc pass; browser-checked landing, login and all dashboard pages. |
| 2026-10-30 | Clinic mail accounts: Settings > Email lets an owner or clinic admin send their clinic's mail from their own Gmail, Outlook or custom SMTP account (migration 0012). 305 backend tests. Known limits: a real send through a clinic's Gmail was not verified end to end; verify-email and password-reset mails stay on the platform sender (a user is not tied to one clinic then); no OAuth sign-in for Gmail (app password only); custom servers are checked as public addresses at save and send time but DNS can change in between; `SECRETS_ENCRYPTION_KEY` must be set outside local development and kept stable; no audit log of changes; fall-back means a clinic with a broken account still sends from the platform address. Root `.env` platform Gmail login currently fails at login, which breaks the patient sign-in browser tests. |
| 2026-10-30 | Reminders and setup UX: appointment reminder emails to patient and doctor (migration 0011, worker cron), Overview setup checklist and booking-link bar. 279 backend tests. Known limits: email only (no SMS/WhatsApp/push/in-app bell); worker not yet rebuilt/run on the live stack; a visit booked within 15 minutes after a reminder time gets that reminder straight away; doctor is mailed only if the staff profile has an email; no per-clinic quiet hours or opt-out link; times are fixed (08:00, midpoint, start); reminders are not sent in the patient's own language. Root `.env` `SMTP_HOST=localhost` breaks mail in Docker (use `mailpit`). |
| 2026-10-29 | Patient portal built: shareable `/book/<clinic-slug>` with a doctor-aware booking flow, email one-time-code sign-in, My appointments (move/cancel), Contact page with call-back form, Ask Maya (FAQs + chat + hand-off to the staff inbox), light/dark/system theme across the app, and an inbox badge. Rules added: one visit per patient per day (portal and Maya; staff exempt); confirmation emails on book/move/cancel; one alert email per hand-off. 264 backend tests and 15 browser tests; phase security review logged (one CSRF finding fixed). Known limits: email sign-in only (no SMS/phone verification); the OTP and session cookie are per clinic and per browser; no embeddable widget or clinic-site script yet; booking page needs the receptionist to be published; the dev clinic has no phone/address saved so the Contact card is empty; the web `me` check logs a harmless 401 in the console when signed out. |
| 2026-10-29 | Demo dental clinic (4 doctors, different hours/week offs, FAQs) and `scripts/seed_dental_clinic.py`; 14 patient-scenario tests. Fixed a chat bug found live: the model lost real service/staff/confirmation ids between turns, so bookings never completed; the prompt now carries a directory of real ids and any pending confirmation. 213 backend tests. Not done yet: customer-facing login/dashboard, browser test of the booking calendar. |
| 2026-10-29 | OpenAI added as an LLM provider (`LLM_PROVIDER=openai`, `OPENAI_API_KEY`, `OPENAI_MODEL`, default `gpt-4.1`) beside Anthropic. 199 backend tests (5 new). Known limits: embeddings are still the local hashing provider; only one tool-call round trip was run live, not a full booking conversation; token usage is recorded but not priced. |
| 2026-10-28 | Roles and branches finished: web uses the five clinic roles; access scope enforced in the API; member role/access endpoints and Team > Manage access screen; branch admins can no longer invite or promote above doctor/receptionist. 194 backend tests (13 new). Known limits: customers, conversations and knowledge are still clinic-wide; no audit log of access changes; only the owner and a receptionist were exercised in the browser. |
| 2026-10-27 | Clinic roles (0006), branches (0007), doctor link/receptionist grants/access scope (0008) and branch-aware availability/appointments (0009) built on `clinic-roles-access`. Backend: 181 tests, ruff, mypy, alembic check all pass. Web, browser and security gate for these not yet done. |
| 2026-10-24 | First phase security gate (phases 1,2,3,5): 8 findings fixed (NUL-byte 500, body size, account lock, header injection, security headers, open redirect, exposed ports, chat booking spam); 146 backend tests. |
| 2026-10-24 | Phase 5 built: AI provider layer, knowledge base, receptionist config, tools + orchestrator, public chat + staff inbox, and Studio/Knowledge/Conversations screens. Fixes: dev LLM leaked prompt text; per-conversation lock added. 135 backend tests. |
| 2026-10-24 | Phase 3 backend (services, staff, availability, appointments) built; fixed a Postgres deadlock under concurrent booking with ordered advisory locks. Dashboard Services/Staff/Calendar/Overview wired. |
| 2026-10-24 | Website wired to the Phase 2 API (auth flows, guard, Settings). Fixed: legacy timezone names (`Asia/Calcutta`) rejected in Docker (added `tzdata`). |
| 2026-10-24 | Phase 2 backend auth, organizations, RBAC, tenant isolation implemented; 53 tests pass. Auth design decided: server-side sessions. |
| 2026-10-24 | Website-first: `apps/web` scaffolded with landing, auth forms and demo dashboard screens. |
| 2026-10-24 | Phase 1 backend foundation implemented and tested locally (7 tests). ARQ chosen. |
| 2026-12-18 | New Maya tool `find_other_clinics`: when this clinic does not offer a service or doctor type, Maya says so, then names up to 3 other active, published clinics that list it (name, address, phone, booking link, matching service names or doctor titles only). Decision by the owner of the project: this replaces the earlier rule that Maya offers no other clinic. **Known limitations:** it matches words in service names, doctor titles and specialty names, not meaning; clinics cannot opt out yet; Maya cannot book with the other clinic; it sends a clinic's patients to competitors by design. Also: Maya now runs on Claude Haiku 5.5 by default (`LLM_PROVIDER=anthropic`, `LLM_MODEL`, `LLM_REFUSAL_FALLBACK=false`); a per-clinic model setting in the dashboard is planned, not built. |
| 2026-12-18 | Guest booking: a patient can book on the web with an email or a phone number, no sign-in code (rate limited, 5/min per IP, `GUEST_BOOKING_PER_MINUTE`); "Booked here before? Sign in with a code" stays for returning patients; "Add to calendar" downloads an .ics. **Known limitations:** guests are not verified (anyone can book with someone else's email, bounded by the one-visit-per-day rule and rate limit); the mobile app still needs the code; a guest sees their visits in My appointments only after signing in. |
| 2026-12-18 | Owner-side polish (see TESTING.md). **Not built:** WhatsApp (needs a provider account), deposits and online payment (needs a payment account), holiday/closed-today banner, in-app welcome tour (the setup checklist stays the guide), clinic-wide starter packs (per-doctor starter services already exist), true word-by-word streaming (the chat already shows "is typing…"), per-clinic model setting, "account does not exist" message. **Known limitations:** Patients page lists name and contact only (no visit history); insights count chats, hand-overs and the first question of each hand-over, not how many chats ended in a booking. |
| 2026-12-18 | Deployment readiness: `docker-compose.prod.yml`, `apps/web/Dockerfile`, `deploy/` (Caddyfile, `.env.production.example`, `deploy.sh`), `docs/DEPLOYMENT.md`, web job in CI, Next.js 16.5.3. The API now starts with migrations and proxy headers in production. **Known limitations:** single-server design (no zero-downtime deploys, no automatic backups: set up the `pg_dump` cron), speech services not included, `@grpc/grpc-js` audit finding via `firebase`, the staging and AWS steps are untested on a real server. |
