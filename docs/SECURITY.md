# Security & Privacy

**Status: requirements baseline; controls are implemented per phase and verified by tests.**

### Implemented so far (Phase 2, covered by tests in `tests/security` and `tests/api`)
- argon2id password hashing; minimum 12 characters; dummy-hash verification so login timing does not reveal accounts; identical 401 for wrong password and unknown email.
- Server-side sessions: random token in httpOnly, SameSite=Lax cookie (`Secure` in production); only its hash is stored; logout and password reset revoke sessions; suspended users are blocked.
- Single-use, expiring email tokens (verify, reset) and invitations bound to the invited email.
- Tenant context from the caller's memberships; `X-Organization-ID` is checked against them; repositories always filter by organization; cross-tenant ids return the same 404 as missing ids.
- RBAC per role; Origin check on unsafe requests (CSRF); per-IP rate limit on auth endpoints.
- Phase 3: every scheduling repository method filters by organization; cross-tenant ids on services, staff, hours, time off and appointments return the same 404 as a missing id (tested); booking with another tenant's service or staff id is refused; double-booking is prevented by a database constraint, not only application checks.
- Phase 5 (AI): the model never receives the organization id (tools are bound server-side); tool arguments are validated against strict typed schemas (extra fields rejected); another tenant's service, staff, document or appointment ids resolve to "not found"; reference text and customer messages are treated as untrusted data (reference text is escaped and fenced, rules say so); a booking needs a prepare step plus a later customer message, and runs through the same policy checks as any customer booking; provider failures, refusals and runaway loops end in a safe reply and a handoff; conversation tokens are stored hashed.
- Phase 5 unverified: how a **real** model behaves under prompt injection (tests use a scripted model and prove the server refuses bad actions, not that the model resists); no customer identity verification beyond the conversation token; no per-tenant AI cost limits; public chat has no bot protection beyond a per-IP rate limit.
- Known gaps: no audit log, no 2FA, no per-account lockout, no Postgres RLS, register reveals an existing email (409), rate limit keyed on the socket IP (needs trusted-proxy handling behind a load balancer).

## Phase security gate (mandatory after every phase)

A phase is not complete until all of this is done and logged below.
1. **Run everything:** unit, API, integration and security tests, lint, types, migration check (see `COMMANDS.md`).
2. **Attack it** from an outsider's and a malicious tenant's point of view. For everything the phase added:
   - *Authentication:* brute force and credential stuffing, account enumeration, session fixation/forgery, token reuse and expiry, password-reset abuse.
   - *Authorization:* change every id (IDOR) across tenants and roles, forged `X-Organization-ID`, mass assignment (extra JSON fields), role matrix per endpoint.
   - *Input:* SQL injection strings, stored/reflected XSS, header injection (CR/LF), NUL and other control characters, oversize bodies and uploads, malformed JSON/types, Unicode tricks, path traversal in file names.
   - *Business-logic abuse:* spam bookings, double spending of tokens, replays, races (parallel requests), idempotency, bypassing prepare/confirm or policy windows.
   - *AI:* prompt injection through customer text and knowledge documents, tool abuse with other tenants' ids, data leakage in replies, cost/abuse loops.
   - *Infrastructure:* exposed ports, default credentials, security headers, CORS/CSRF, open redirects, error and log leakage (secrets, PII, SQL parameters), dependency audit (`npm audit`, `pip-audit`), container user.
3. **Every finding becomes a failing test first**, then a fix, then stays in `tests/security/`.
4. **Log** findings, fixes and residual risks in the table below; update the controls above.

### Phase security review log
| Date | Scope | Method | Findings fixed | Residual risk (not fixed) |
|---|---|---|---|---|
| 2026-10-24 | Phases 1, 2, 3, 5 (first full pass) | 11 attacker probes in `tests/security/test_attacks.py`, live probes against the Docker stack and the browser, `npm audit`, `pip-audit` | See "Findings of the first pass" | See "Residual risks" |
| 2026-10-28 | Clinic roles and branches (access scope) | Code review, then 13 failing tests before the fix (`tests/security/test_access_scope_http.py`), browser check | (1) Access scope was built but not enforced: any branch admin, doctor or receptionist could read and change every doctor, branch and appointment. (2) A branch admin could invite or promote someone to clinic admin or branch admin. (3) No way to manage links, grants or branches. Now: out-of-scope doctors, branches and appointments look missing (404), explicit picks are refused (403), restricted admins cannot touch access outside their branches, nobody can change their own role or access, a clinic admin cannot create or change an owner, and a role change clears old access. | Customers, conversations and the knowledge base are clinic-wide for every role that can read them; no audit log of role or access changes; access checks cost one extra query per request; downgrade migrations not tested with data |
| 2026-10-29 | Patient portal (email one-time code, patient sessions, public booking API, call-back, hand-off alerts) | Tests first (`tests/security/test_patient_session_isolation.py`, `test_patient_appointment_isolation.py`, `test_csrf.py`, plus API tests for lockout/expiry/resend), live probes on the running stack through the web proxy (cookie flags, wrong-code lockout, resend gap, 13-request flood, foreign origin, unknown clinic, 600 KB body), browser run with real OpenAI, `npm audit` 0, `pip-audit` clean | (1) The CSRF origin check exempted all of `/api/v1/public/`, but `/public/{slug}/patient/*` acts on a patient cookie: a foreign `Origin` was accepted. Failing test first (`test_patient_endpoints_with_a_cookie_session_refuse_foreign_origins`), then those paths are checked like staff routes; the widget chat and call-back form stay open. Held up: 6th wrong code returns 429 even with the right code; a new code within 60 s is refused; 11th code request in a minute is 429; session cookie is `HttpOnly; SameSite=lax; Path=/api/v1/public/<slug>` (`Secure` in production); a cookie from clinic X is signed out on clinic Y; patient B gets the same 404 for patient A's visit as for a random id; unknown clinic 404; 600 KB body 413; responses never include staff emails or notes | (a) Email sign-in codes are 6 digits hashed with the row id only (no server secret): tries and the 10-minute life limit guessing online, but a database leak within 10 minutes would let codes be brute-forced offline. (b) An attacker can send sign-in emails to any address, at most 10 per minute per IP and 1 per minute per address. (c) No CAPTCHA on the call-back form (limit: 5 per minute per IP), so a distributed flood still fills the inbox. (d) A patient who books with different emails has separate histories; no SMS/phone verification. (e) Sessions are 30 days with no "sign out everywhere". (f) The page checks `me` first, so the browser console logs a harmless 401 when signed out |
| 2026-10-31 | Specialty masters, doctor specialty and starter services, Maya routing, Talk-or-Type page | Attacker pass over: cross-clinic leakage of private specialties/qualifications/starter services (masters lists, staff, public catalog, Maya routing and directory), role escalation on masters write and starter-services (existing role tests), starter-services on another clinic's doctor, routing bypass by prompt injection in patient text, emergency bypass, intake notes storage, stored XSS in specialty text, mass assignment on staff create/update. 5 new tests in `tests/security/test_specialty_isolation.py`, 1 injection chat test and 2 browser tests plus these existing tests: role escalation on masters write `tests/api/test_masters_custom.py::test_only_owner_and_clinic_admin_may_write`, on starter-services `tests/api/test_staff_specialty.py::test_copy_needs_the_services_permission`; routing bypass `tests/api/test_chat_specialty.py::test_booking_a_doctor_outside_the_matched_specialty_needs_the_patients_choice` and the new `::test_injection_text_in_a_patient_message_does_not_unlock_another_specialty`; emergency bypass `::test_an_emergency_overrides_routing_and_booking`, `::test_the_server_adds_112_when_the_model_ignores_an_emergency` and `tests/unit/test_specialty_routing.py::test_a_negated_emergency_phrase_still_counts_on_purpose`; intake notes `::test_booking_notes_are_dropped_while_a_specialty_is_matched` (no intake table exists); cross-clinic `tests/security/test_specialty_isolation.py`, `tests/api/test_masters_custom.py::test_other_clinics_row_is_not_found`, `tests/api/test_staff_specialty.py::test_other_clinics_private_ids_are_rejected`, `tests/api/test_chat_specialty.py::test_a_private_specialty_routes_only_for_its_own_clinic`; XSS also in the browser (`apps/web/e2e/visitor-isolation-and-xss.spec.ts`: `<img src=x onerror=window.__xss=1>` as specialty and qualification renders as text on the dashboard and the patient page, `window.__xss` stays undefined); visitor isolation in the browser (same spec, two contexts); live walk with the real OpenAI model | No defects found; all 5 new tests passed on first run (so they are regression guards, not fixed findings). Server-side facts relied on: routing is computed from the patient's words by code and a doctor outside the matched specialty needs the patient's explicit choice; the emergency check runs on the server and adds 112 even if the model ignores it; booking notes are dropped while a specialty is matched; the only `dangerouslySetInnerHTML` in the web app is the static theme script | Keyword routing can be steered by a patient who names another specialty (by design: the patient chooses); the model can skip `find_specialty` and then nothing is enforced; a clinic's own `wording_notes` go into its own prompt (a clinic can only affect its own chat); the 112 sentence is not saved to history on the hand-off path; a stray "hiii maya" message in the demo thread was traced to a second process using the same shared browser and token (no leak, see TESTING.md); real-model resistance to prompt injection tested only on the three flows above |

### Findings of the first pass (all fixed and covered by tests)
1. **NUL bytes (and other control characters) in any text field caused an unhandled 500, and the error log included the SQL parameters (e.g. a password hash).** Now: a body guard rejects NUL (422); single-line fields reject all control characters, free-text fields reject all but line breaks and tabs; DB errors hide parameters; unexpected errors return a generic 500.
2. **No limit on request size** (a multi-megabyte JSON body was fully parsed). Now 413 above 500 KB (300 KB for uploads), also for chunked bodies.
3. **Brute force across many addresses**: only a per-address limit existed. Now 5 failed logins per account lock it for 15 minutes (counted for unknown emails too, cleared by a successful login or a password reset). Trade-off: an attacker can lock a victim out for 15 minutes; the victim can still reset the password.
4. **Email header injection** via CR/LF in organization names (used in invitation subjects): names are single-line validated.
5. **Missing security headers** on the API and the website (nosniff, frame denial, referrer policy, no-store on API responses, permissions policy, CSP `frame-ancestors`/`base-uri`/`form-action`/`object-src`); `X-Powered-By` removed.
6. **Open redirect risk** in the login `next` parameter (`/\evil.com`, `//evil.com`, absolute URLs): only same-site paths are followed; verified in a browser.
7. **Database, Redis, API and Mailpit ports were published on all interfaces** with default passwords. Now bound to `127.0.0.1`.
8. **Visitors could fill the calendar through the chat** (unlimited confirmed bookings per conversation). Now at most 3 upcoming appointments per conversation.
- Held up under attack: SQL injection text (stored literally), mass assignment (`is_platform_admin`, `status`, `slug`, foreign `organization_id` ignored), session fixation (planted cookie never valid), forged cookies, cross-tenant ids on every resource, stored XSS in chat messages and service names (rendered as text, no dialog, no injected elements), upload file names (never used as paths), spoofed `X-Forwarded-For` (does not bypass the per-address limit), public endpoints leak only the intended fields.
- Dependencies: `npm audit` found 0 vulnerabilities; `pip-audit` flagged only `pip` itself in the dev environment (upgraded).

### Clinic mail accounts (2026-10-30)
Clinics enter their own SMTP login (Settings > Email). Controls and tests (`tests/api/test_org_mail_settings.py`):
- Password encrypted at rest (Fernet, `SECRETS_ENCRYPTION_KEY`; saving is refused with 503 outside local/test when no key is set), write-only in the API, absent from every response.
- Outbound SMTP is a server-side request chosen by a tenant, so: only ports 25/465/587/2525; Gmail and Outlook fix the server (a client-sent host is ignored); a custom host must resolve only to public addresses (loopback, private and link-local such as 169.254.169.254 are refused), checked on save and before every send; the check is skipped only in local/test, where Mailpit is local.
- Only owner/clinic admin can read or change it; other clinics and other roles get 403 or nothing.
- Failures show a fixed sentence, never the server's text. Mail falls back to the platform sender so a bad setup cannot lose confirmations or lock staff out.
- Residual: the DNS check and the connection are separate lookups (a rebinding host could change in between); mail sent from a clinic's own account is not covered by our SPF/DKIM; a lost or rotated key makes saved passwords unreadable (they must be re-entered); no audit log of who changed the account.

### Residual risks (known, not yet fixed)
- No TLS/HSTS yet (deployment); session cookie is `Secure` only when `ENVIRONMENT=production`, so production must set it. No strict `script-src` CSP (Next.js inline scripts need nonces).
- Behind a load balancer, rate limits use the socket address: configure trusted proxy headers (`--forwarded-allow-ips`) or all users share one limit.
- Public chat and sign-up have no CAPTCHA/bot defence beyond per-address limits; no per-tenant AI cost cap, so a flood of conversations costs money.
- Registering with an existing email reveals the account exists (409). No 2FA, no audit log, no Postgres RLS.
- Staff role can read all appointments including customer emails; customer identity is only the conversation token.
- Uploaded/knowledge text and chat content are stored in plain text; logs may contain emails; SMTP login and TLS are supported (Resend) but only tested with a fake server, not yet against Resend itself; the API key lives only in the gitignored `.env`.
- Specialty routing is keyword-based and English only; no medical advice is given, an emergency phrase gets the 112 reply and no booking, but unusual wording of an emergency is not detected. Private specialty and qualification text is shown to the patients of the clinic that wrote it.
- A real model's resistance to prompt injection is untested (tests use a scripted model).

## Principles
- Tenant isolation first. Deny by default. Backend is the only authority.
- AI output is untrusted input; tools are narrow and validated.
- Retrieved and uploaded content is data, never instructions.

## Controls
| Area | Requirement |
|---|---|
| Passwords | Strong hashing (argon2id/bcrypt); never stored or logged in plaintext |
| Sessions/tokens | httpOnly secure cookies or short-lived access + rotating refresh; CSRF/CORS matched to design |
| Authorization | Role + resource checks on every endpoint; tenant scope in repositories; optional RLS |
| API keys | Shown once, stored hashed, scoped, rotatable, revocable, usage-limited |
| Provider credentials | Encrypted at rest; never in browser code or client env |
| Webhooks | HMAC signature + timestamp (replay window); verify inbound |
| Input/output | Schema validation, output encoding |
| Rate limiting | Per IP / key / tenant; stricter on public and auth endpoints |
| Uploads | Type, size, content validation; malware/parsing sandboxing; resource limits |
| SSRF | Allow-list/deny private ranges for webhook URLs and fetches |
| Logging | Structured, redacted; no passwords, tokens, secrets, payment data, or needless conversation content |
| Audit | Privileged and booking-changing actions recorded |
| Supply chain | Dependency and container scanning in CI |

## AI-specific threats
- **Prompt injection** (customer messages, documents): system instructions separated; content delimited and treated as data; tools re-authorized server-side regardless of model output.
- **Cross-tenant retrieval:** every retrieval query filtered by organization and document scope; tested.
- **Unauthorized actions:** customer can only act on own appointments; confirmation required for consequential changes.
- **Fabrication:** tool results are the only source of slots, prices, booking ids, and success.
- **Cost abuse:** token limits, iteration caps, per-tenant quotas.

## Threat checklist (review each phase)
- [ ] IDOR / manipulated IDs, URLs, query params
- [ ] Cross-tenant via AI tools, workers, retrieval
- [ ] Auth bypass, session fixation, token theft
- [ ] Brute force / enumeration (login, reset, booking lookup)
- [ ] Public endpoint abuse (spam bookings, chat flooding)
- [ ] Malicious uploads
- [ ] Webhook replay/forgery
- [ ] Secret leakage in logs/errors/client bundle

## Privacy
- Collect and record customer consent; support export and deletion.
- Define retention for conversations, customers, audit logs.
- Voice recordings require explicit consent notices and region-specific handling. Phone calls (Phase 5B, clinics in India): spoken notice at call start, recording off by default, and call data is health-related so it is treated as sensitive. Applicable rules (DPDP Act 2023, telecom rules) **to be confirmed with legal counsel**.
- Identify applicable regional regulations before launch (e.g. GDPR, India DPDP) — **to be confirmed with legal counsel**.
- Use synthetic data in dev and tests; never commit real customer data or `.env` files.

## Incident response (to write)
Contacts, key rotation procedure, breach notification steps.
