# Testing Strategy

**Status: backend foundation tests exist (Phase 1); frontend and E2E not started.** Rule: never claim a test passed unless it was run; never skip or disable tests to get green without a recorded justification.

## Tooling
- Backend: pytest, pytest-asyncio, HTTPX; isolated PostgreSQL test database (real Postgres for transactional/concurrency tests).
- Frontend: component tests + Playwright E2E (including responsive viewports).
- Static: ruff (lint/format), mypy/pyright, ESLint, `tsc --strict`, Alembic migration check (up/down, no drift).
- External providers mocked; synthetic data only.

## Layout
`services/api/tests/{unit,integration,api,security}`, `apps/web/tests`.

## Required coverage
**Auth & tenancy**
- Register, login, logout, token/session lifecycle, email verification, reset
- Membership and role permissions
- Cross-tenant access attempts via ID, URL, query manipulation
- Knowledge retrieval isolation

**Scheduling & booking**
- Availability and timezone conversion (incl. DST)
- Breaks, holidays, exceptions
- Simultaneous booking attempts (no overlap)
- Duplicate requests / idempotency
- Reschedule and cancellation policies, lead times, limits
- Auto staff assignment without conflicts

**AI**
- Invalid tool arguments rejected
- Unauthorized tool actions rejected
- Prompt-injection attempts in messages and documents
- Confirmation required before commit; no success claim without backend success
- Bounded iterations, timeouts, provider failure fallback

**Integrations & commercial**
- Notification retries, no duplicate delivery
- Webhook signing, verification, retry handling
- API key scope/rotation/revocation
- Entitlement enforcement in backend
- API validation and error format

**E2E journeys**
- Org registers → configures → adds service/staff → widget chat → booking → confirmation
- Reschedule/cancel journey
- Mobile viewport checks

## Commands (fill in as tooling lands)
```
# backend (from services/api; needs `docker compose up -d db redis` and DATABASE_URL/REDIS_URL, see DEPLOYMENT.md)
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy && .venv/bin/pytest
# frontend: not yet created
# e2e: not yet created
```

## Gate per module
Every module is tested right after it is developed, and results are logged below before the next module starts (see the Module completion protocol in [DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md)).

## Phase gate: unit + integration + attacker review
After each phase run everything in `COMMANDS.md` ("Backend checks and tests"), then the attacker-perspective review described in [SECURITY.md](SECURITY.md#phase-security-gate-mandatory-after-every-phase). Security findings live as permanent tests in `services/api/tests/security/` (`test_attacks.py` is the first-pass probe set).

## Gate per phase
Lint, type check, migrations, unit + integration tests pass; results recorded in the phase summary.

## Results log
| Date | Phase | Suite | Result |
|---|---|---|---|
| 2026-10-24 | 1 | `ruff check`, `ruff format --check` | clean |
| 2026-10-24 | 1 | `mypy` (strict, 44 files) | no issues |
| 2026-10-24 | 1 | `pytest` unit (3), api (2), integration (2: `/ready` against real Postgres+Redis; Alembic downgrade/upgrade/check) | 7 passed |
| 2026-10-24 | 2 | `ruff check`, `ruff format --check`, `mypy` (strict, 74 files) | clean |
| 2026-10-24 | 2 | `pytest` full suite: unit (security, permissions, config), api (auth lifecycle), security (tenant isolation, RBAC/invitations, CSRF), integration (DB/migrations incl. 0002 up/down/check, SMTP delivery to Mailpit) | 53 passed |
| 2026-10-24 | 2 | Docker smoke: migrate dev DB, `POST /auth/register` returned 201 + httpOnly cookie, verification email delivered to Mailpit | verified manually |
| 2026-10-24 | 4 (web) | Manual browser E2E (Playwright MCP) against the live stack (Docker API/DB/Mailpit + `next start`): guard redirect; register with validation errors; session cookie httpOnly/Lax; verify email from Mailpit link; edit business, add location, invite; logout/login incl. wrong password; invited signup -> verify -> accept -> staff read-only UI; forgot/reset password, token reuse rejected | pass. Found+fixed 4 bugs (timezone alias, hidden-field validation, logout redirect race, single-use token spent while logged out). **Not automated; no Playwright test suite yet** |
| 2026-10-24 | gate 1 | Security gate over phases 1,2,3,5: 11 attacker probes (`tests/security/test_attacks.py`) found 8 issues; all fixed. Live probes on the Docker stack (headers, NUL, 2 MB body, spoofed X-Forwarded-For, port binding), browser open-redirect and stored-XSS checks, `npm audit` (0), `pip-audit` (pip only). Full suite after fixes | 146 passed, ruff + mypy (124 files) clean |
| 2026-10-24 | 5 | `ruff`, `mypy` (strict, 122 files) | clean |
| 2026-10-24 | 5 | `pytest` full suite: +7 provider/adapter tests, +4 chunking, +4 knowledge API, +2 knowledge isolation, +1 receptionist config file (4), +15 chat/orchestrator tests (booking flow, confirm-before-commit, tool validation, ownership, change window, handoff, provider failure, refusal, runaway loop, limits, concurrent messages), +2 chat isolation; migrations 0004-0005 up/down/drift | 135 passed (repeated 19 times; 12 repeats of chat+concurrency tests) |
| 2026-10-24 | 5 | One full-suite run reported 19s of test time but 389s of wall clock after the tests passed; not reproduced in 19 further runs (stack dump armed). Probably the machine was suspended; unexplained | open |
| 2026-10-24 | 5 (web) | Manual browser E2E (live API + Mailpit, **mock LLM**): knowledge add FAQ/text, search test and miss; receptionist edit, preview chat, publish; visitor chats through the public API; staff inbox reply, resolve; `lint`, `tsc`, `build`. Found + fixed: dev LLM echoed prompt rules, "saved" message vanished on re-key | pass. **A real model has not been run**; no automated UI tests |
| 2026-10-24 | 3 | `ruff`, `mypy' (strict, 92 files) | clean |
| 2026-10-24 | 3 | `pytest` full suite: +14 availability-engine unit tests, +18 services/staff/availability/booking API tests, +4 cross-tenant scheduling tests, +4 concurrency/DB-constraint tests, +4 booking-policy tests, migration 0003 up/down/drift | 98 passed |
| 2026-10-24 | 3 | Concurrency tests repeated 25 times after the fix (before the fix they failed ~1 run in 3 with a Postgres deadlock) | 0 failures in 25 runs |
| 2026-10-24 | 3 (web) | Manual browser E2E on live stack: services add/validate, staff + service assignment + weekly hours (split shift), booking from open slots, buffer/overlap slots disappear, reschedule, cancel; `npm run lint`, `tsc`, `build` | pass. Not automated |
| 2026-10-24 | 2 | `pytest` after adding `tzdata` + legacy-timezone test | 54 passed, ruff, mypy clean |
| 2026-10-24 | 4 (web) | `npm run lint`, `tsc --noEmit`, `npm run build` (11 routes) | pass |
| 2026-10-24 | 4 (web) | Manual browser check (Playwright MCP): landing, calendar at 1280px, dashboard at 390px, register validation errors, no console errors | pass; fixed clipped short calendar blocks. **No automated Playwright tests yet** |
| 2026-10-24 | 1 | Docker: `api` + `worker` images built; `/health` and `/ready` returned ok; worker started | verified manually |
