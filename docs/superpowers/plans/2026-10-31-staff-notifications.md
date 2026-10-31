# Staff notifications Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give clinic staff a dashboard bell with an unread list, plus matching emails, for booking changes, hand-offs, call-back requests and mail-account failures.

**Architecture:** A `notifications` table (one row per recipient per event) with a small API; one service function `notify_users` that resolves nothing itself but inserts rows and sends best-effort emails; recipient helpers built on the existing access scope; existing call sites (appointment service, handoff, call-back endpoint, org mail) call it. The dashboard header gets a polling bell.

**Tech Stack:** FastAPI, SQLAlchemy 2 async, Alembic, ARQ cron, Next.js 16, Playwright.

**Spec:** `docs/superpowers/specs/2026-10-31-staff-notifications-design.md`

## Global Constraints

- Migration number 0016 (latest is 0015). Every migration has a tested downgrade. Tenant isolation tests keep passing; existing backend tests (459+) keep passing.
- Notification kinds (exact): `appointment.booked`, `appointment.rescheduled`, `appointment.cancelled`, `handoff.requested`, `callback.requested`, `mail.failed`.
- Recipients: appointment events go to the appointment's doctor (always, even if scope would hide the branch), plus owner, clinic admin, and receptionists/branch admins whose scope allows that appointment (`AccessScope.allows_appointment`). Hand-off and call-back go to owner, clinic admin, receptionist. Mail failure goes to owner and clinic admin.
- The actor (staff user who caused the event) is skipped; patient/Maya actions have no actor. A reschedule is one event; status changes create nothing.
- One bell row and at most one email per event per person. A user with no usable email gets the bell row only; inactive/suspended users get nothing. A doctor with no login but a staff email gets the email only.
- Notification text carries names, service, doctor, time, branch only: never symptoms, intake answers, chat text or booking notes.
- A failing email sender or notification error never fails the action that caused it.
- Mail-failure notices: at most one per clinic per hour; bell item is reliable, email best effort.
- API: `GET /notifications` (latest 50, cursor paging, `unread` filter), `GET /notifications/unread-count`, `POST /notifications/{id}/read`, `POST /notifications/read-all`; own notifications only (another user's id → 404).
- Bell polls every 30 seconds and pauses while the tab is hidden. Read items older than 30 days are deleted; unread never auto-deleted.
- Module protocol (CLAUDE.md): tests run and logged in `docs/TESTING.md`; update `docs/DEVELOPMENT_PLAN.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md`, `COMMANDS.md`; record known limits. Test env: run `. /private/tmp/claude-501/-Users-sigma-StudioProjects-ai-receptionist/076cd7c0-62c7-4835-b9ce-8fa99a94616a/scratchpad/test-env.sh` before backend tests.

## Review Focus

1. A reschedule made by a receptionist: the doctor and admins are notified, the receptionist actor is not (Task 2).
2. A doctor with no linked login but a staff email gets the email only; with neither, nothing and no error (Task 2).
3. A failing SMTP sender during booking, cancel and hand-off does not fail the request or lose the bell row (Tasks 2, 3).
4. No booking notes, intake or chat text appears in any notification or email (Tasks 2, 3).
5. A user cannot read, mark or enumerate another user's or another clinic's notifications by guessing ids (Task 1).

---

### Task 1: Notifications table, model and read API

**Files:**
- Create: `services/api/alembic/versions/0016_notifications.py`, `services/api/app/models/notification.py`, `services/api/app/repositories/notifications.py`, `services/api/app/schemas/notification.py`, `services/api/app/api/v1/endpoints/notifications.py`
- Modify: `services/api/app/models/__init__.py`, `services/api/app/api/v1/router.py`
- Test: `services/api/tests/api/test_notifications_api.py`

**Interfaces:**
- Produces table `notifications(id, organization_id FK, user_id FK users, kind, title, body, link, entity_type, entity_id NULL, created_at, read_at NULL)` with index `(user_id, read_at, created_at desc)`. `NotificationRepository.add_many(rows)`, `.list_for(user_id, org_id, unread, limit, cursor)`, `.unread_count(user_id, org_id)`, `.mark_read(user_id, org_id, id) -> bool`, `.mark_all_read(user_id, org_id) -> int`, `.delete_read_older_than(cutoff) -> int`.
- Endpoints per Global Constraints; response item: id, kind, title, body, link, created_at, read (bool).

- [ ] **Step 1: Write failing tests:** list returns only the caller's rows newest first, capped at 50 with a working cursor; `unread=true` filters; unread-count counts all unread beyond 50; mark-read sets read_at once (second call idempotent); read-all marks only the caller's rows; another user's id and another clinic's id both return 404; unauthenticated 401.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Implement migration 0016, model, repository, schemas, endpoints.** Downgrade drops the table.
- [ ] **Step 4: Run new tests, the full suite, ruff, mypy, `alembic check`, downgrade/upgrade round trip.**
- [ ] **Step 5: Commit** — `git commit -m "Add notifications table and read API, migration 0016"`

---

### Task 2: `notify_users`, recipients and appointment events

**Files:**
- Create: `services/api/app/services/staff_notifications.py`
- Modify: `services/api/app/services/appointments.py` (booked/rescheduled/cancelled call sites), the endpoints/use cases that call them so the acting staff user id can be passed
- Test: `services/api/tests/api/test_notify_appointments.py`

**Interfaces:**
- Produces: `async def notify_users(db: AsyncSession, org_id: uuid.UUID, user_ids: Iterable[uuid.UUID], *, kind: str, title: str, body: str, link: str, entity_type: str | None = None, entity_id: uuid.UUID | None = None, actor_user_id: uuid.UUID | None = None, extra_emails: Iterable[str] = ()) -> None` (skips the actor and inactive users, inserts one row per user, then sends one best-effort email per user with a usable address plus each `extra_emails` address, swallowing and logging all email errors).
- `async def appointment_recipients(db, appointment) -> tuple[set[uuid.UUID], list[str]]`: user ids (doctor's linked login via `Membership.staff_id`, owner, clinic admins, and branch admins/receptionists whose built scope `allows_appointment(staff_id, location_id)`) and extra emails (the doctor's staff email only when no linked login exists).
- Event call sites pass `actor_user_id` (None for patient/Maya/system).

- [ ] **Step 1: Write failing tests:** booking by patient notifies the doctor (bell + email), owner and a receptionist who has that doctor granted, and not a receptionist without a grant or outside the branch, nor another clinic; a receptionist rescheduling notifies the doctor and owner but not themselves (Review Focus 1); cancel by the doctor does not notify that doctor; a doctor with no login but a staff email gets only the email, none gets nothing and no error (Review Focus 2); a sender that raises does not fail the booking and the bell row still exists (Review Focus 3); inactive user gets nothing; body/title contain doctor, service, time, branch, patient name but not booking notes, symptoms or chat text (Review Focus 4); status-only changes create nothing; one event never creates two rows for the same user (a user who is both doctor-linked and admin).
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Implement `notify_users`, `appointment_recipients` and wire the three call sites.** Email subjects follow the existing style (clinic name suffix), body links to `/dashboard/calendar`.
- [ ] **Step 4: Run new tests, full suite, ruff, mypy.**
- [ ] **Step 5: Commit** — `git commit -m "Notify staff of booked, rescheduled and cancelled appointments"`

---

### Task 3: Hand-off and call-back through the same path

**Files:**
- Modify: `services/api/app/services/notifications.py` (`notify_staff_handoff`), `services/api/app/api/v1/endpoints/portal.py` (call-back endpoint), the chat hand-off caller
- Test: `services/api/tests/api/test_handoff_alerts.py` (extend), `services/api/tests/api/test_callback_request.py` (extend)

**Interfaces:**
- Consumes: `notify_users` (Task 2).
- `notify_staff_handoff(db, organization, conversation, *, kind: str = "handoff.requested")`: still once per conversation (existing `state["alerted"]` rule), now creates bell rows for owner, clinic admin and receptionist users and keeps the existing email content; the call-back endpoint passes `kind="callback.requested"` so each person gets ONE bell row and ONE email for a call-back (no second handoff email). Titles: "Patient needs a person" / "Call-back requested". Bodies carry the patient's name, phone for call-backs, never the chat text.

- [ ] **Step 1: Write failing tests:** hand-off creates a bell row per eligible user and the existing email still goes out once per person; a call-back creates exactly one row and one email per person with kind `callback.requested` (Review Focus: no double); a second hand-off on the same conversation notifies nobody; a failing sender does not fail the chat or the call-back (Review Focus 3); the notification body contains no chat message text (Review Focus 4); existing handoff tests unchanged and green.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the notification, handoff and callback tests and the full suite.**
- [ ] **Step 5: Commit** — `git commit -m "Add bell items for hand-offs and call-back requests"`

---

### Task 4: Mail-account failure notice

**Files:**
- Modify: `services/api/app/integrations/messaging/org_mail.py`, `services/api/app/services/mail_settings.py`
- Test: `services/api/tests/api/test_org_mail_failure_notice.py`

**Interfaces:**
- When a clinic account test fails, or a live send falls back to the platform sender, call `notify_users(kind="mail.failed")` for owner and clinic admin with title "Clinic email is not working" and a body from the existing `explain()` text (no credentials). De-duplicate: skip if a `mail.failed` notification for that clinic exists in the last hour. The email for this event is best effort and goes through the platform sender.

- [ ] **Step 1: Write failing tests:** failed test-send creates one bell row for owner and clinic admin; a second failure within the hour creates none; a failure after the hour creates one; the body never contains the password or username; a fallback during a booking confirmation does not fail the booking.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Implement,** taking care that the notice itself cannot recurse through the failing clinic account.
- [ ] **Step 4: Run tests and the full suite.**
- [ ] **Step 5: Commit** — `git commit -m "Tell owners when the clinic mail account fails"`

---

### Task 5: Old read notifications cleanup

**Files:**
- Modify: `services/api/app/workers/settings.py`, `services/api/app/repositories/notifications.py`
- Test: `services/api/tests/api/test_notifications_cleanup.py`

**Interfaces:**
- ARQ cron `cleanup_notifications` once a day: calls `delete_read_older_than(now - 30 days)`.

- [ ] **Step 1: Write failing tests:** read rows older than 30 days are deleted; read rows newer, and unread rows of any age, stay.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Implement the repository call and cron registration.**
- [ ] **Step 4: Run tests and full suite.**
- [ ] **Step 5: Commit** — `git commit -m "Delete read notifications after 30 days"`

---

### Task 6: Dashboard bell

**Files:**
- Create: `apps/web/src/components/dashboard/notification-bell.tsx`, a small hook for polling
- Modify: the dashboard header/layout component that hosts the top bar, API client and types
- Test: `apps/web/e2e/notifications.spec.ts`

**Interfaces:**
- Consumes: the Task 1 endpoints. Produces: a bell button with an unread badge (caps display at 99+), a dropdown listing items (title, body, relative time, unread dot), "Mark all read", item click → mark read then navigate to `link`. Polls `unread-count` every 30 seconds, stops while `document.hidden`, refetches on tab focus; full list fetched only when opened. Keyboard accessible, light/dark themes, empty state "You're all caught up".

- [ ] **Step 1: Write failing Playwright tests** (no auth-rate-limit blowups: reuse one clinic per spec): after a patient books through the API the doctor's bell shows 1; opening it shows the booking, clicking it marks it read and goes to the calendar; "Mark all read" clears the badge; a receptionist without that doctor's grant sees no item for it; polling stops when the page is hidden (stub `document.hidden`, assert no new unread-count requests).
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Build the bell and wire polling.**
- [ ] **Step 4: Run `npm run lint`, `npx tsc --noEmit`, the new spec and the existing dashboard specs (in batches a minute apart; auth is rate limited). Do not run `npm run build` if a dev server is using `.next`; the final task does.**
- [ ] **Step 5: Commit** — `git commit -m "Add the dashboard notification bell"`

---

### Task 7: Gate — full run, attacker review, docs

**Files:**
- Modify: `docs/TESTING.md`, `docs/DEVELOPMENT_PLAN.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md`, `COMMANDS.md`

- [ ] **Step 1: Run everything and record exact counts:** full backend suite, ruff, mypy, `alembic check`, downgrade to base and back on a scratch database, web lint, `tsc`, `npm run build` (stop and restart the dev server as COMMANDS.md describes), Playwright in batches.
- [ ] **Step 2: Browser walk** on the seeded demo clinic: patient books through Maya; the doctor's bell shows it; mark read; the owner receives the email in Mailpit; trigger a call-back and see exactly one item and one email per person.
- [ ] **Step 3: Attacker review:** cross-user and cross-clinic read/mark by id guessing and by listing; leaking notification text to a branch-scoped user outside their branch; health detail in text; email header injection via patient name; notification flood via repeated call-back or booking spam (rate limits still apply); XSS in rendered title/body; a failing sender or database error rolling back the action. Each real finding: failing test, fix, log.
- [ ] **Step 4: Update docs,** including known limits (email only, no preferences, polling not push, no patient-side notices, no SMS/WhatsApp).
- [ ] **Step 5: Commit** — `git commit -m "Log notification results, update plan and security docs"`

---

## Self-review notes

- Spec coverage: bell and API (T1, T6), recipients and appointment events (T2), hand-off and call-back (T3), mail failure with hourly de-duplication (T4), 30-day cleanup (T5), done-means tests and docs (T7).
- All eight builder-check rulings are in Global Constraints and tasks: doctor mapping and email-only doctor (T2), own appointments beat scope (T2), call-back single event (T3), actor rules (T2), reschedule as one event (T2), mail-failure reliability (T4), no-email and inactive users (T2), paging and unread count (T1).
- Task 2 depends on Task 1's repository; Tasks 3 and 4 depend on Task 2's `notify_users`; Task 6 depends on Task 1's API.
