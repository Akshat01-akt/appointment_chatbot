# Patient booking portal — design

Date: 2026-10-29. Status: approved in conversation (mock-up A, email one-time code, contact page + Maya hand-off). Items marked **(my call)** were decided by the builder, not the owner.

## Intent
A clinic shares one link (`/book/<clinic-slug>`). A patient opens it without an account and can book a visit with a chosen doctor at a time that fits that doctor's weekly hours, see and change their visits, ask Maya (the AI receptionist) questions, and reach a real person. Each clinic is its own tenant; the slug in the URL decides whose doctors and slots appear.

## Goals
- Book in about a minute: treatment → doctor (or "any") → day → time → details → confirm. Only real, free slots are shown. Doctors' days off are visibly unavailable.
- "My appointments": sign in with an email one-time code; list upcoming/past visits; reschedule and cancel within the service's notice window.
- "Ask Maya" panel: quick answers (the clinic's own FAQs) and a live chat in the same panel. Maya can answer, book, reschedule and cancel for a signed-in patient.
- Contact page: clinic phone, email, address, hours, a call-back request form, and a way into the chat. A request or a Maya hand-off lands in the staff inbox that already exists.

## Non-goals
- No patient passwords, no payments, no SMS sign-in (needs a provider account; email only in v1), no multi-clinic search, no staff-side redesign, no mobile app.

## Anti-goals (failure even if it "works")
- A patient seeing or changing another patient's appointment, or another clinic's data.
- A booking the doctor cannot honour (outside hours, on leave, double-booked).
- Chat that invents ids/times or confirms before the patient says yes.
- Public endpoints that leak staff emails, private notes or other patients' names.

## Decisions
1. **Public access gate (my call):** the portal and its endpoints exist only for an active clinic whose receptionist is **published** — the same switch that already controls the public chat. Otherwise they answer 404.
2. **Identity:** a patient is identified by a verified email, per clinic. `POST patient/otp` emails a 6-digit code (10 min, single use, 5 wrong tries then locked, 60 s resend gap, per-IP rate limit; the response never says whether the email is known). `POST patient/verify` returns a session in an httpOnly, SameSite=Lax cookie (30 days; Secure in production), stored hashed. A session is bound to one clinic and one email.
3. **Booking requires a verified email (my call):** the details step sends a code; "Confirm booking" is enabled once verified. This stops fake bookings and gives the patient access to their visits afterwards. Phone is an optional extra field.
4. **Public data:** `GET catalog` returns active services and active doctors (name, title, which services, working weekdays), clinic name/timezone/hours/contact — never emails or notes. `GET availability` reuses the staff availability engine with the lead time enforced, limited to the service's booking window.
5. **Appointments** created and changed through the existing appointment service as the *customer* actor, so lead time, notice window, overlap guard and per-patient cap apply unchanged. A patient's appointments are those whose customer has the session's email in that clinic.
6. **Maya + session:** the chat request may carry the patient session. With it, the chat tools treat the patient's appointments (not only those made in the current conversation) as "own", use the verified email for bookings, and the prompt tells Maya who is signed in. Without it, today's behaviour stays (only appointments made in this conversation), and Maya tells the patient to sign in under "My appointments" to change older visits.
7. **Human contact (my call):** `POST callback-request` creates a conversation with status *human*, handoff reason "Call-back request", and one customer message holding the details, so it shows in the dashboard inbox. Maya's existing `request_human_handoff` does the same for a chat. In the portal chat, a human-status conversation shows "A team member will reply here" and polls for staff replies.
8. **FAQ quick answers (my call):** `GET faqs` returns the clinic's published FAQ knowledge entries (question + answer). No FAQs → the panel shows only the chat.
9. **Front end:** new route group in `apps/web`: `/book/[slug]` (booking), `/book/[slug]/appointments`, `/book/[slug]/contact`; same teal/ink look and fonts as the dashboard; the Ask Maya panel is shared across the three pages. Motion only answers an action (step opening, time picked, booking confirmed) and respects reduced-motion.
10. **Migration 0010:** `patient_otps` and `patient_sessions`, both with `organization_id` and cleaned up when expired.

## Constraints
- Tenant isolation on every query; new tables carry `organization_id`.
- Same-origin cookie through the Next.js `/api/v1` proxy; CSRF origin check applies to writes.
- Each module: tests first, run, log in `docs/TESTING.md`; phase gate and attacker review in `docs/SECURITY.md`.

## Left to the builder
File layout, component breakdown, copy, exact rate limits, polling interval, empty/error states, and test structure.

## Known limits (to record)
Email sign-in only; a patient who books with different emails sees them separately; cancelled-by-clinic notices are not emailed yet; no automated browser test suite (browser runs are manual and logged).

## Addendum (2026-10-29, owner's follow-up)
11. **One visit per patient per day:** a patient (by verified email) may hold only one *confirmed* appointment per clinic-local day, in the portal and in Maya's chat (409 `one_per_day`; reschedule onto a day that already has another visit is refused). Staff booking through the dashboard is not restricted **(my call)**.
12. **Confirmation emails:** after a patient books, reschedules or cancels (portal or chat), they get an email with clinic, doctor, local time, address and the link to manage it. Sending is best effort and never fails the booking. Email is the verified channel; phone confirmation by SMS needs a provider account and is deferred.
13. **Hand-off alerts:** when Maya hands a chat to a person (or a call-back request arrives) the conversation goes to the dashboard inbox as *human*, the clinic's owner/admins/receptionists get an email ("A patient wants to talk to you"), the inbox shows an unread count badge in the navigation, and the patient is told a team member will reply in the same chat. One alert email per conversation.
14. **Theme switch:** Light / Dark / System on the whole web app (marketing, auth, dashboard, patient portal). Stored in `localStorage` (`theme`), applied before first paint to avoid a flash; default System.
