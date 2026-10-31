# Staff notifications (dashboard bell and email) — design

Date: 2026-10-31. Status: draft for approval. Branch: `clinic-roles-access`.

## Intent and why

Today the clinic team only hears about two things: Maya handing a chat to a person (one email per conversation to owner, clinic admin and receptionist), and the reminder emails. A doctor does not hear when a patient books, moves or cancels with them; a receptionist does not hear about call-back requests; an owner does not know when the clinic's own mail account has stopped working. Patients already get booking, change, cancel and reminder emails.

This phase gives staff a dashboard bell with an unread list and matching emails for the events that need a person. Patients stay on email only (decided by the user: no SMS or WhatsApp for now).

## Goals

- A bell in the dashboard header shows an unread count, opens a list (newest first), lets the user mark one or all as read, and links each item to the right screen.
- Events that create a notification, and who gets it:
  - Appointment booked, moved or cancelled (by anyone: staff, patient or Maya): the doctor of that appointment, plus receptionists, clinic admins and owner who can see that appointment's branch.
  - Maya hands a chat to a person: owner, clinic admin, receptionist (the email exists; add the bell).
  - Patient call-back request: owner, clinic admin, receptionist (branch-scoped receptionists only for their branches if the request carries a branch, otherwise all).
  - The clinic's mail account fails its test or a live send falls back to the platform sender: owner and clinic admin.
- Each event also sends an email to the same people, except that the person who caused the event does not get a notification for their own action.
- Notifications never block or fail the action that caused them.

## Non-goals

- SMS, WhatsApp, push or browser notifications (the user chose email only).
- Per-user preferences or mute settings (all-or-nothing for now).
- Patient-side in-app notifications.
- Real-time sockets; the bell polls.
- Digest or batching emails.
- Row-level security and audit logs (paused separately).

## Anti-goals (failure even if tests pass)

- A user sees another clinic's notifications, or another user's, or notifications about a branch they cannot see.
- An email flood: one email per event per person at most, and one bell item per event per person.
- Patient health detail (symptoms, intake answers, chat text) in a notification or email. Only names, service, doctor, time, branch.
- A failing email provider breaks a booking, a cancellation or the chat.
- The bell slows the dashboard (polling must be cheap, indexed, and pause when the tab is hidden).

## Constraints

- Existing stack: FastAPI, SQLAlchemy async, Alembic, Next.js 16. Migration number next after 0015 is 0016.
- Reuse the existing email sender (clinic account with platform fallback), the existing access-scope logic for who can see which branch/doctor, and the existing handoff email.
- Tenant isolation tests and CLAUDE.md module protocol apply (tests run and logged, docs updated, limitations recorded).
- Emails go through the worker or the same best-effort path used by `notify_appointment` (the builder chooses; it must not run slow SMTP inside the request).

## Decided design

- Table `notifications`: id, `organization_id`, `user_id` (recipient), `kind` (stable string such as `appointment.booked`, `handoff.requested`, `callback.requested`, `mail.failed`), `title`, `body` (short, no health detail), `link` (dashboard path), `entity_type`, `entity_id`, `created_at`, `read_at` (null while unread). Index on `(user_id, read_at, created_at desc)`.
- API: `GET /notifications?unread=&limit=&cursor=` (own only), `GET /notifications/unread-count`, `POST /notifications/{id}/read`, `POST /notifications/read-all`. A user can only read and mark their own.
- Creation: one service function `notify_users(db, org_id, user_ids, kind, title, body, link, entity, actor_user_id)` that skips the actor, inserts the rows and queues the emails; the existing call sites (appointment service, handoff, callback-request endpoint, mail test/fallback) call it.
- Recipient resolution: a helper `recipients_for_appointment(db, appointment)` and a helper for clinic-wide roles, both respecting branch scope.
- Dashboard: bell with unread badge in the header, polling every 30 seconds and stopping while the tab is hidden; dropdown list with mark-read and "mark all read"; clicking an item marks it read and navigates to its link. Light and dark themes, keyboard accessible.
- Old items: the list shows the latest 50; a nightly or opportunistic cleanup deletes read items older than 30 days (builder's choice of mechanism).

## Left to the builder

- Exact email wording and subject lines (consistent with existing emails).
- Whether emails are queued through ARQ or sent best-effort after commit.
- Polling hook design and the bell/dropdown component structure.
- Cleanup mechanism for old read items.
- The mail-failure de-duplication rule (at most one failure notification per clinic per hour is sensible).

## Calls made by me (not the user), for review

- Recipients as in the Goals list; the actor is excluded.
- Doctors are notified for their own appointments only.
- No per-user preferences.
- Bell polls every 30 seconds, paused when the tab is hidden.
- Mail-failure notices at most once per clinic per hour.
- Read items older than 30 days are deleted.
- Branch-scoped staff only get notifications for branches they can see.

## More calls made by me, after the builder check

- A doctor is mapped to a login through the existing doctor link (migration 0008). A doctor with a linked login gets the bell item and the email; a doctor with no login but a staff email gets the email only; a doctor with neither is skipped.
- A doctor is always notified about their own appointments, even if the access scope would hide that branch from them (own appointments win over branch scope).
- A call-back request is one event, not two. It goes through the existing handoff path but is recorded as `callback.requested`, replacing the plain handoff email for that case (one bell item and one email per person). It has no branch field, so it goes to all owner, clinic admin and receptionist users.
- Patient and Maya actions have no staff actor, so nobody is skipped. A staff action skips only that actor; the doctor still hears about a reschedule made by a receptionist.
- A reschedule is one event, `appointment.rescheduled`, even if the code does cancel plus rebook underneath. Status changes (confirmed, completed, no-show) create no notification.
- Mail-failure notices: the bell item is the reliable channel; the email is best effort.
- A user with no usable email gets the bell item only. Inactive or suspended users get nothing.
- The list shows the latest 50 with cursor paging for more; the unread count covers all unread items; unread items are never deleted automatically.

## Done means

- Tests: each event creates the right bell rows for the right people and none for others (including the actor, other clinics, other branches); read/unread/read-all; isolation; a failing email sender does not break the action; no health detail in notification text; polling endpoint stays within query count limits.
- Browser/Playwright: book as a patient, the doctor's bell shows one unread item, opening it marks it read and goes to the calendar; mark all read; receptionist branch scoping.
- Full backend suite, ruff, mypy, `alembic check`, downgrade tested; web lint, tsc, build; e2e in batches.
- Results logged in `docs/TESTING.md`; `docs/DEVELOPMENT_PLAN.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md` and `COMMANDS.md` updated with known limits.
