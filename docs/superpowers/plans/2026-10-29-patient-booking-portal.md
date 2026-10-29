# Patient Booking Portal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A shareable `/book/<clinic-slug>` portal where patients book with a doctor's real slots, manage visits after an email code, ask Maya (FAQs + live chat), and reach a person.

**Architecture:** New public, tenant-scoped FastAPI routes (`/public/{slug}/...`) reuse the existing availability and appointment services as the *customer* actor; a small patient-session layer (email one-time code → hashed session cookie) identifies patients. The portal chat reuses the existing chat orchestrator, which gains a patient identity. A new Next.js route group renders the approved mock-up.

**Tech Stack:** FastAPI, SQLAlchemy async, Alembic, Postgres/Redis, pytest; Next.js 16 (read `apps/web/node_modules/next/dist/docs/` before writing routes), React 19, TanStack Query, react-hook-form + zod, Tailwind.

**Spec:** `docs/superpowers/specs/2026-10-29-patient-booking-portal-design.md`

## Global Constraints
- Portal endpoints answer 404 unless the clinic is active and its receptionist is **published** (`_live_receptionist` in `app/api/v1/endpoints/public.py`).
- One-time code: 6 digits, valid 10 minutes, single use, 5 wrong tries then locked, 60 s between sends, stored hashed, response never reveals whether an email is known.
- Patient session: 30 days, httpOnly, SameSite=Lax, Secure when `ENVIRONMENT=production`, cookie name `patient_<slug>`, path `/api/v1/public/<slug>`, token stored hashed (`hash_token`), bound to one organization + one email.
- Every new table has `organization_id`; every query filters by it. Public responses never include staff emails, notes, or other patients' data.
- Customers act through `AppointmentService` with `Actor.CUSTOMER` (lead time, notice window, overlap guard, cap unchanged).
- Tests use `DATABASE_URL=postgresql://receptionist:<POSTGRES_PASSWORD from .env>@localhost:5434/ai_receptionist_test` (URL-encode any `@` as `%40`).
- Per `CLAUDE.md`: after each module run tests + ruff + mypy (+ web lint/tsc), log in `docs/TESTING.md`, update `docs/DEVELOPMENT_PLAN.md` and `COMMANDS.md`. Do not commit unless the user asks.
- One confirmed appointment per patient email per clinic-local day for customer-initiated bookings; confirmation emails on book/reschedule/cancel; one hand-off alert email per conversation; theme choice stored in `localStorage` key `theme`.
- UI: reuse `--font-display` / `--font-body` and the teal/ink tokens from `globals.css`; motion only responds to an action; honour `prefers-reduced-motion`.

## Review Focus
1. Brute-forcing the 6-digit code (many tries, many IPs, resend spam) — locked after 5 wrong tries; resend within 60 s refused; expired/used codes rejected. Pinned in Task 2.
2. Patient A cancelling/rescheduling patient B's appointment id (same clinic) — same 404 as "does not exist". Pinned in Task 4.
3. A session cookie from clinic X replayed against clinic Y — treated as signed out. Pinned in Task 2.
4. Two patients booking the same slot at once — one 201, one 409, no double booking. Pinned in Task 4.
5. Call-back form abuse (empty, huge, no consent, rapid repeats) — validated and rate limited. Pinned in Task 5.

---

### Task 1: Patient tables, settings and migration 0010

**Files:**
- Create: `services/api/app/models/patient.py`, `services/api/alembic/versions/0010_patient_portal.py`
- Modify: `services/api/app/models/__init__.py` (register models), `services/api/app/core/config.py`
- Test: `services/api/tests/unit/test_config.py` (settings defaults); migration check via alembic

**Interfaces:**
- Produces: `PatientOtp(organization_id, email, code_hash, expires_at, attempts: int, consumed_at: datetime | None, created_at)`; `PatientSession(organization_id, email, token_hash unique, expires_at)`; settings `patient_otp_ttl_minutes=10`, `patient_otp_max_attempts=5`, `patient_otp_resend_seconds=60`, `patient_session_days=30`, `patient_booking_per_minute=20`, `callback_per_minute=5`.

- [ ] **Step 1:** Add test `test_patient_settings_defaults` asserting the six defaults above on `Settings(...)`. Run it; expect FAIL (attributes missing).
- [ ] **Step 2:** Add the settings to `Settings`; add the two models (use `IdTimestampMixin`, index `(organization_id, email)` on both, unique `token_hash`); write migration 0010 creating both tables with `organization_id` FK `ON DELETE CASCADE`.
- [ ] **Step 3:** From `services/api`: `alembic upgrade head`, `alembic downgrade -1`, `alembic upgrade head`, `alembic check` (against the test DB). Expected: all succeed, check reports no drift. Run the settings test: PASS.

### Task 2: Email one-time code and patient session

**Files:**
- Create: `services/api/app/services/patient_auth.py`, `services/api/app/api/v1/endpoints/patient.py`, `services/api/app/schemas/patient.py`
- Modify: `services/api/app/api/v1/router.py` (include the new router under `/public/{slug}`)
- Test: `services/api/tests/api/test_patient_auth.py`, `services/api/tests/security/test_patient_session_isolation.py`

**Interfaces:**
- Produces: `PatientAuthService(db, org, settings, email_sender)` with `async request_code(email: str) -> None`, `async verify(email: str, code: str) -> str` (returns raw session token; raises `AppError(400,"invalid_code")` / `(429,"too_many_attempts")`), `async session_email(token: str | None) -> str | None`.
- Produces: dependency `current_patient(slug) -> PatientContext(org: Organization, email: str)` (401 `not_signed_in` if absent/expired/other clinic); optional `optional_patient(slug) -> PatientContext | None`.
- Endpoints: `POST /public/{slug}/patient/otp {email}` → 204; `POST .../patient/verify {email, code}` → 200 `{email}` + `Set-Cookie`; `GET .../patient/me` → `{email, name|null}`; `POST .../patient/logout` → 204.

- [ ] **Step 1:** Write failing tests (use the memory email outbox like `tests/helpers.token_from`; adapt to extract the 6-digit code): `test_code_is_emailed_and_signs_the_patient_in` (cookie `patient_<slug>` httpOnly, `me` returns email, logout clears it); `test_unknown_and_known_emails_get_the_same_response`; `test_wrong_code_five_times_locks_the_code` (6th try with the right code → 429); `test_code_is_single_use_and_expires` (second use 400; freeze/advance past 10 min by setting `expires_at` in the DB → 400); `test_resend_within_60_seconds_is_refused` (429); `test_unpublished_clinic_has_no_portal` (404).
- [ ] **Step 2:** Security test `test_session_cookie_of_one_clinic_is_signed_out_on_another` (two clinics; replay clinic X's token as clinic Y's cookie name → `me` 401) and `test_patient_cannot_use_staff_endpoints` (patient cookie on `/api/v1/appointments` → 401).
- [ ] **Step 3:** Run the tests; expect FAIL.
- [ ] **Step 4:** Implement the service (code via `secrets.randbelow(10**6)` zero-padded, stored with `hash_token`, constant-time compare, increment `attempts` on each wrong try; session token via `new_token()` stored with `hash_token`) and the endpoints. Rate-limit `otp` and `verify` with `rate_limit("patient_auth")`. Cookie flags per Global Constraints.
- [ ] **Step 5:** Run `pytest tests/api/test_patient_auth.py tests/security/test_patient_session_isolation.py -q -p no:logging`; expect PASS. Log in `docs/TESTING.md`.

### Task 3: Public catalog, availability, FAQs and contact info

**Files:**
- Create: `services/api/app/api/v1/endpoints/portal.py`, `services/api/app/schemas/portal.py`
- Modify: router include
- Test: `services/api/tests/api/test_portal_catalog.py`

**Interfaces:**
- Endpoints (all `GET /public/{slug}/...`): `catalog` → `{clinic:{name,timezone}, services:[{id,name,description,duration_minutes,price_minor,currency}], doctors:[{id,name,title,service_ids,working_weekdays:[0-6]}]}`; `availability?service_id&date&staff_id?` → `[{staff_id,start_at}]` (lead time enforced; 422 beyond `max_advance_days`); `faqs` → `[{question,answer}]` from published FAQ documents; `contact` → `{name,phone,email,address,hours:[{weekday,start,end}],locations:[...]}` from active locations and clinic hours.
- Consumes: `AvailabilityService.slots(service, day, staff_id=..., enforce_lead_time=True)`; `_live_receptionist` (move it to a shared helper module if needed, keep its behaviour).

- [ ] **Step 1:** Write failing tests against `build_dental_clinic` (tests/dental_clinic.py): `test_catalog_lists_only_active_services_and_doctors_without_emails`; `test_working_weekdays_match_each_doctors_schedule` (Rao `[0..4]`, Shah `[1,3,5]`); `test_availability_hides_days_off_and_respects_lead_time` (Sunday empty; a slot inside the 60-min lead time absent); `test_availability_rejects_a_service_from_another_clinic` (404); `test_faqs_and_contact_come_from_the_clinic`; `test_unpublished_clinic_returns_404_everywhere`.
- [ ] **Step 2:** Run; expect FAIL. Implement the endpoints; rate-limit `availability` (`rate_limit("portal")`). Run; expect PASS.

### Task 4: Patient bookings — create, list, cancel, reschedule

**Files:**
- Modify: `services/api/app/api/v1/endpoints/patient.py`, `services/api/app/schemas/patient.py`
- Test: `services/api/tests/api/test_patient_appointments.py`, `services/api/tests/security/test_patient_appointment_isolation.py`

**Interfaces:**
- Consumes: `current_patient`, `AppointmentService.create/cancel/reschedule(..., actor=Actor.CUSTOMER)`.
- Endpoints: `POST /public/{slug}/patient/appointments {service_id, staff_id?, start_at, name, phone?, consent: true, notes?}` → 201 appointment (customer email = session email; `consent` must be true); `GET .../patient/appointments` → upcoming + past for customers with that email; `POST .../patient/appointments/{id}/cancel {reason?}`; `POST .../patient/appointments/{id}/reschedule {start_at, staff_id?}`. Response shape: `{id,status,service_name,doctor_name,start_at,end_at,can_change:bool}`.

- [ ] **Step 1:** Write failing tests: `test_signed_in_patient_books_in_a_doctors_hours` (201; staff calendar shows it); `test_booking_needs_a_signed_in_patient_and_consent` (401 / 422); `test_outside_hours_day_off_and_wrong_service_are_rejected` (409, 409, 422 `staff_not_eligible`); `test_patient_lists_cancels_and_reschedules_own_visit` (slot freed after cancel); `test_changes_inside_the_notice_window_are_refused`; `test_two_patients_racing_for_one_slot` (`asyncio.gather`; one 201, one 409).
- [ ] **Step 2:** Security tests: `test_patient_cannot_touch_another_patients_appointment` (404 for cancel and reschedule, identical to a random id); `test_patient_of_one_clinic_cannot_see_another_clinics_visits`.
- [ ] **Step 3:** Run; expect FAIL. Implement; rate-limit creation (`patient_booking_per_minute`). Run; expect PASS.

### Task 4b: One visit per patient per day, and confirmation emails

**Files:**
- Modify: `services/api/app/services/appointments.py`, `services/api/app/ai/tools/definitions.py` (prepare_booking/prepare_reschedule early check)
- Create: `services/api/app/services/notifications.py`
- Test: `services/api/tests/api/test_one_visit_per_day.py`, `services/api/tests/api/test_booking_emails.py`

**Interfaces:**
- Produces: `AppointmentService.ensure_one_per_day(email, start, *, ignore: uuid.UUID | None = None)` raising `AppError(409, "one_per_day", ...)`, used on create/reschedule when `actor == Actor.CUSTOMER`. `async notify_appointment(db, org, appointment, kind: Literal["booked","rescheduled","cancelled"]) -> None` (best effort, logs and swallows send errors).

- [ ] **Step 1:** Failing tests: `test_second_visit_on_the_same_local_day_is_refused` (portal, then chat tool says `one_per_day`); `test_next_day_and_a_cancelled_visit_do_not_count`; `test_reschedule_onto_a_busy_day_is_refused_but_same_day_move_is_fine`; `test_staff_can_still_book_two_on_one_day`; `test_booking_sends_a_confirmation_email` (outbox has one message to the patient with doctor, local time, manage link); `test_reschedule_and_cancel_send_emails`; `test_email_failure_does_not_fail_the_booking`.
- [ ] **Step 2:** Run; expect FAIL. Implement; run; expect PASS.

### Task 5: Call-back request into the staff inbox

**Files:**
- Modify: `services/api/app/api/v1/endpoints/portal.py`, `services/api/app/schemas/portal.py`
- Test: `services/api/tests/api/test_callback_request.py`

**Interfaces:**
- Endpoint: `POST /public/{slug}/callback-request {name, phone, email?, message?, preferred_time?, consent: true}` → 202 `{reference}`. Creates a `Conversation` (channel web, status HUMAN, `handoff_reason="Call-back request"`, customer_name/email) with one customer `Message` holding the details; rate limited by `callback_per_minute`; text fields length-capped.

- [ ] **Step 1:** Write failing tests: `test_callback_request_appears_in_the_staff_inbox` (owner `GET /api/v1/conversations` lists it as human with the phone number in the first message); `test_callback_needs_consent_and_a_phone` (422); `test_oversized_or_repeated_requests_are_rejected` (field over cap → 422; more than `callback_per_minute` in a minute → 429); `test_callback_is_scoped_to_its_clinic` (other clinic's inbox empty).
- [ ] **Step 2:** Run; expect FAIL. Implement using `ConversationRepository`; run; expect PASS.

### Task 5b: Hand-off alerts to the clinic team

**Files:**
- Modify: `services/api/app/services/notifications.py`, `services/api/app/ai/tools/definitions.py` (`request_human_handoff`), `services/api/app/api/v1/endpoints/portal.py` (callback), `services/api/app/api/v1/endpoints/conversations.py`
- Test: `services/api/tests/api/test_handoff_alerts.py`

**Interfaces:**
- Produces: `async notify_staff_handoff(db, org, conversation) -> None` (one email per conversation, recorded in `conversation.state["alerted"]`; recipients = verified members with role owner/admin/receptionist); `GET /api/v1/conversations/needs-attention` → `{count: int}` of conversations in `human` status not yet resolved.

- [ ] **Step 1:** Failing tests: `test_handoff_emails_the_team_once` (two handoff calls → one email per recipient); `test_callback_request_alerts_the_team`; `test_needs_attention_count_follows_handoff_and_resolve`; `test_doctors_do_not_get_alert_emails`; `test_patient_is_told_a_team_member_will_reply`.
- [ ] **Step 2:** Run; expect FAIL. Implement; run; expect PASS.

### Task 6: Maya knows the signed-in patient

**Files:**
- Modify: `services/api/app/api/v1/endpoints/public.py` (accept optional patient), `services/api/app/services/chat.py` (`patient_email` param), `services/api/app/ai/tools/definitions.py` (`ToolContext.patient_email`, own-appointments scope, prepare_booking email), `services/api/app/ai/orchestration/chat.py` (directory line)
- Test: `services/api/tests/api/test_chat_patient_session.py`

**Interfaces:**
- Produces: `ToolContext.patient_email: str | None`. `_own_appointments_query` returns appointments where `conversation_id == ctx.conversation.id` **or** (`patient_email` set and `customer_id` in customers of this organization with that email). `prepare_booking` uses `ctx.patient_email` when set (ignoring any other email the model passes). The directory block gains `Signed-in patient: <name/email>` when set.

- [ ] **Step 1:** Write failing tests with the scripted LLM (`tests/chat_helpers`): `test_signed_in_patient_can_cancel_a_visit_booked_on_the_page` (book via the patient API, then chat `prepare_cancellation` + `confirm_pending_action` → status cancelled); `test_anonymous_chat_still_sees_only_its_own_conversation` (same appointment id → `unknown_appointment`); `test_booking_uses_the_verified_email` (model passes another email; stored customer email is the session's); `test_prompt_names_the_signed_in_patient`.
- [ ] **Step 2:** Run; expect FAIL. Implement; run the new tests and the full suite; expect all PASS (existing chat tests unchanged).

### Task 7: Web foundation and the booking steps

**Files:**
- Create: `apps/web/src/app/book/[slug]/layout.tsx`, `apps/web/src/app/book/[slug]/page.tsx`, `apps/web/src/lib/patient-api.ts`, `apps/web/src/lib/patient-types.ts`, `apps/web/src/components/patient/{patient-shell,booking-flow,step,day-strip,time-grid,visit-summary}.tsx`
- Modify: `apps/web/src/app/globals.css` only if a token is missing

**Interfaces:**
- Produces: `patientApi(slug)` returning typed functions `catalog()`, `availability(serviceId, date, staffId?)`, `faqs()`, `contact()`, `requestCode(email)`, `verifyCode(email, code)`, `me()`, `logout()`, `book(body)`, `appointments()`, `cancel(id)`, `reschedule(id, startAt)`, `callback(body)`, `chat(message, token?)`, `history(token)`. Shell props `{slug, children}`; shows clinic name, nav (Book a visit, My appointments, Contact) and the Maya button.

- [ ] **Step 1:** Read `node_modules/next/dist/docs/` for dynamic route params, client components and `cacheComponents` rules; follow them.
- [ ] **Step 2:** Build the layout, shell and booking steps (service → doctor → day strip → time grid → summary card) from the approved prototype (`.superpowers/brainstorm/*/content/patient-booking-prototype.html`), with real data from `patientApi`. Days off disabled; times grouped morning/afternoon/evening; an unpublished/unknown slug shows a plain "This booking page isn't available" state.
- [ ] **Step 3:** Run `npm run lint && npx tsc --noEmit` in `apps/web`; expect clean.

### Task 8: Details, email code and confirmation

**Files:**
- Create: `apps/web/src/components/patient/{details-step,code-field,booked-dialog}.tsx`
- Modify: `booking-flow.tsx`

- [ ] **Step 1:** Details step (name, email, optional phone, consent) → "Send code" → six-digit field with resend countdown (60 s) and clear errors (wrong code, locked, expired). Signed-in patients skip straight to Confirm.
- [ ] **Step 2:** "Confirm booking" posts `book`; on 409 show "That time was just taken" and refresh the slots; on success show the animated check and ticket with "See my appointments" / "Book another visit".
- [ ] **Step 3:** `npm run lint && npx tsc --noEmit && npm run build`; expect clean. Browser check (Playwright MCP) against the seeded clinic: book Dr Shah at a real slot, see it on the staff calendar. Log in `docs/TESTING.md`.

### Task 9: My appointments

**Files:**
- Create: `apps/web/src/app/book/[slug]/appointments/page.tsx`, `apps/web/src/components/patient/{appointments-list,reschedule-dialog,sign-in-card}.tsx`

- [ ] **Step 1:** Signed-out → email + code card; signed-in → upcoming and past lists with status badge; Reschedule opens the same day-strip/time-grid for that doctor; Cancel asks to confirm and explains the notice window when a change is refused (`can_change=false` disables with a reason).
- [ ] **Step 2:** Lint, tsc, build. Browser check: sign in with a code from Mailpit (`http://localhost:8025`), reschedule, cancel, confirm the staff calendar changed. Log results.

### Task 10: Ask Maya panel (FAQs + chat + hand-off)

**Files:**
- Create: `apps/web/src/components/patient/maya-panel.tsx`

- [ ] **Step 1:** Panel shows FAQ questions (tap to reveal the answer, no AI call) above a live chat (conversation token kept in `sessionStorage`; typing indicator; error and "assistant unavailable" states). Sends the patient cookie automatically so Maya can manage the patient's visits.
- [ ] **Step 2:** When the reply status is `human`, show "A team member will reply here" and poll `history` every 5 s (stop on close/unmount); show staff messages as "Team".
- [ ] **Step 3:** Lint/tsc/build. Browser check with real OpenAI: ask an FAQ, ask availability, book, then (signed in) cancel through Maya; ask for a person and see the conversation in the dashboard inbox; reply from the dashboard and see it in the panel. Log results.

### Task 11: Contact page

**Files:**
- Create: `apps/web/src/app/book/[slug]/contact/page.tsx`, `apps/web/src/components/patient/contact-form.tsx`

- [ ] **Step 1:** Show phone (tel link), email, address, weekly hours from `contact`, a call-back form (name, phone, optional email/message/preferred time, consent) with success state, and a "Chat with Maya" button that opens the panel.
- [ ] **Step 2:** Lint/tsc/build. Browser check: submit a call-back, see it in the dashboard inbox. Log results.

### Task 11b: Light / Dark / System theme switch

**Files:**
- Create: `apps/web/src/components/theme-toggle.tsx`, `apps/web/src/lib/theme.ts`
- Modify: `apps/web/src/app/layout.tsx` (pre-paint script), `apps/web/src/app/globals.css` (`[data-theme]` overrides replace the media-query-only dark tokens), dashboard nav, marketing layout, patient shell

**Interfaces:**
- Produces: `type Theme = "light" | "dark" | "system"`; `ThemeToggle` (accessible three-way control); `localStorage.theme`; `<html data-theme="light|dark">` set before paint, `system` follows `prefers-color-scheme` live.

- [ ] **Step 1:** Implement; `npm run lint && npx tsc --noEmit && npm run build`.
- [ ] **Step 2:** Browser check (Playwright MCP): switch each mode on landing, dashboard and patient portal, reload to confirm it persists with no flash, and emulate `prefers-color-scheme` for System. Log in `docs/TESTING.md`.

### Task 12: Phase verification, security review and docs

- [ ] **Step 1:** Backend: `ruff check . && ruff format --check . && mypy && pytest -q -p no:logging`; expected: all pass, new test count recorded. `pip-audit`, `npm audit --omit=dev`.
- [ ] **Step 2:** Rebuild Docker `api worker`; seed with `scripts/seed_dental_clinic.py`; run the full patient journey in the browser at 1280 px and 390 px (book, sign in, reschedule, cancel, Maya, contact), with `prefers-reduced-motion` on once, checking there are no console errors.
- [ ] **Step 3:** Attacker-perspective review in `docs/SECURITY.md` (code brute force, cross-clinic cookie, ID guessing, callback spam, catalog leakage, open redirect none); turn any finding into a failing test, fix, re-run.
- [ ] **Step 4:** Update `docs/TESTING.md`, `docs/DEVELOPMENT_PLAN.md` (status table, change log, limits), `docs/PRD.md` if scope text changed, and `COMMANDS.md` (portal URL, new settings).
