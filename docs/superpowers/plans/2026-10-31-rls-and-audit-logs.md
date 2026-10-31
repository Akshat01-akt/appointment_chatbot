# Row-level security and audit logs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make Postgres refuse cross-clinic access with row-level security, and record an append-only audit log that owners and clinic admins can read.

**Architecture:** The API and worker connect as a restricted role, `receptionist_app`. Every clinic-owned table has a policy keyed on a transaction-local setting, `app.org_id`. A SQLAlchemy `after_begin` hook re-applies that setting on every transaction from `session.info`, so the 58 `commit()` calls in the app cannot drop it. Audit rows are written by one helper inside the caller's transaction.

**Tech Stack:** Postgres 16 (pgvector), SQLAlchemy 2 async, Alembic, FastAPI, ARQ, Next.js 16, Playwright.

**Spec:** `docs/superpowers/specs/2026-10-31-rls-and-audit-logs-design.md`

## Global Constraints

- The app role is not a superuser, has no `BYPASSRLS`, owns no tables and cannot change schema.
- Policy expression: `organization_id = nullif(current_setting('app.org_id', true), '')::uuid`, as both `USING` and `WITH CHECK`, with `ENABLE` and `FORCE ROW LEVEL SECURITY`.
- An unset `app.org_id` returns no rows and writes nothing.
- `audit_logs` is append-only for the app role: `INSERT` and `SELECT` only.
- Audit rows are written in the same transaction as the change they describe.
- Audit rows never hold passwords, codes, tokens, keys, message text or document text.
- Audit log is readable by owner and clinic admin only.
- Every migration has a tested downgrade.
- No RLS on `users`, `sessions`, `email_tokens` (platform-wide, not clinic-owned).
- Module protocol (CLAUDE.md): after each task's module, run tests, ruff, mypy, `alembic check`; log in `docs/TESTING.md`; update `docs/DEVELOPMENT_PLAN.md`; update `COMMANDS.md` if a command, port or env var changed.

## Review Focus

1. A request that commits mid-way (many handlers do) must still be scoped for its later queries: pinned in Task 2.
2. A patient session cookie from clinic A presented on clinic B's `/book/<slug>` must not see B's or A's data: pinned in Task 3.
3. A background task with no request (the reminder cron, the clinic-mail send at `org_mail.py:114`) must set its own clinic and must not crash or read other clinics: pinned in Tasks 2 and 4.
4. Audit events caused by a patient or the AI (no user row) must still be recorded with the right actor type: pinned in Task 6.
5. Changing the clinic mail password must audit the change without the password or its ciphertext in the row: pinned in Task 7.

---

### Task 1: Restricted database role and split connection URLs

**Files:**
- Create: `services/api/alembic/versions/0013_app_database_role.py`
- Modify: `services/api/app/core/config.py`, `services/api/alembic/env.py`, `services/api/tests/conftest.py`, `docker-compose.yml`, `.env.example` files, `COMMANDS.md`
- Test: `services/api/tests/api/test_db_role.py`

**Interfaces:**
- Produces: setting `migration_database_url: PostgresDsn | None` (falls back to `database_url`); env `MIGRATION_DATABASE_URL` and `APP_DB_PASSWORD`. `get_engine()` keeps using `database_url`, which now points at `receptionist_app`. Test fixtures: `owner_engine` (session-scoped, owner role, used for truncate and migrations).

- [ ] **Step 1: Write the failing test**

```python
async def test_app_role_is_restricted():
    async with get_engine().connect() as conn:
        row = (await conn.execute(text(
            "select current_user, rolsuper, rolbypassrls from pg_roles where rolname = current_user"
        ))).one()
    assert row == ("receptionist_app", False, False)

async def test_app_role_cannot_change_schema():
    async with get_engine().connect() as conn:
        with pytest.raises(ProgrammingError):
            await conn.execute(text("create table should_fail (id int)"))
```

- [ ] **Step 2: Run to verify it fails** — `pytest tests/api/test_db_role.py -v`. Expected: FAIL (current user is `receptionist`).
- [ ] **Step 3: Add `migration_database_url`** to `Settings`; make `alembic/env.py` use it when set.
- [ ] **Step 4: Write migration 0013.** Creates `receptionist_app` (`LOGIN`, password from `APP_DB_PASSWORD`, no superuser, no `BYPASSRLS`) if absent; grants `USAGE` on schema and `SELECT, INSERT, UPDATE, DELETE` on all current tables plus `ALTER DEFAULT PRIVILEGES` for future ones; grants sequence usage. Downgrade revokes and drops the role.
- [ ] **Step 5: Point tests at two roles.** `conftest.py`: the migration subprocess and `clean_state` truncate use the owner URL (`MIGRATION_DATABASE_URL`); `get_engine()` uses the app role URL.
- [ ] **Step 6: Update `docker-compose.yml`** so `api` and `worker` get the app-role `DATABASE_URL` and the one-off migration step gets `MIGRATION_DATABASE_URL`. Update `COMMANDS.md` and the `.env.example` files.
- [ ] **Step 6b: Add a startup guard** in `app/main.py` lifespan: query the connected role and refuse to start (outside `ENVIRONMENT=test` is not exempt) if it is a superuser, has `BYPASSRLS`, or owns any application table. Test: `test_startup_guard_rejects_owner_role` using the owner URL.
- [ ] **Step 7: Run the full suite.** Expected: 305 passed plus the 3 new. (Nothing is policy-enforced yet, so existing tests must still pass as the restricted role. Fix any missing grant.)
- [ ] **Step 8: Commit** — `git commit -m "Add restricted receptionist_app database role and split migration URL"`

---

### Task 2: Per-transaction tenant setting

**Files:**
- Create: `services/api/app/db/tenant.py`
- Modify: `services/api/app/db/session.py`, `services/api/app/dependencies/auth.py`, `services/api/app/api/v1/endpoints/public.py`, `services/api/app/api/v1/endpoints/portal.py`, `services/api/app/integrations/messaging/org_mail.py`
- Test: `services/api/tests/unit/test_tenant_setting.py`

**Interfaces:**
- Produces: `def set_tenant(db: AsyncSession, org_id: uuid.UUID | None) -> None` stores the id in `db.sync_session.info["org_id"]` and applies it to the open transaction now. An `after_begin` listener on `Session` re-applies `set_config('app.org_id', <id or ''>, true)` for every later transaction. `set_user(db, user_id)` does the same for `app.user_id` (used by membership lookups in Task 3).
- Consumes: `TenantContext.org_id`.

- [ ] **Step 1: Write the failing tests**

```python
async def test_unset_setting_sees_nothing(seed_two_orgs):
    async with session() as db:
        assert (await db.execute(text("select count(*) from services"))).scalar_one() == 0

async def test_setting_survives_commit(seed_two_orgs):
    async with session() as db:
        set_tenant(db, seed_two_orgs.a)
        await db.execute(text("select 1")); await db.commit()
        rows = (await db.execute(text("select distinct organization_id from services"))).all()
        assert rows == [(seed_two_orgs.a,)]

async def test_setting_does_not_leak_between_pooled_connections(seed_two_orgs):
    ...  # clinic A session closes; a fresh session on the same pool sees nothing
```

(Fixtures use policies from Task 3, so mark these tests to run once Task 3 lands: write them now, expect failure until then; the pool-leak test is the one that must stay green forever.)

- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Implement `app/db/tenant.py`** with `set_tenant`, `set_user` and the `after_begin` listener registered once on `sqlalchemy.orm.Session`. Use `set_config(..., true)` only, never `SET` or `SET LOCAL` at connection level, so a pooled connection cannot carry a clinic id.
- [ ] **Step 4: Wire it.** `get_tenant_context` calls `set_tenant` after resolving the membership. The public chat and portal routes call it right after resolving the clinic from the slug. The background mail send at `org_mail.py:114` calls it with the clinic id it already has.
- [ ] **Step 5: Run unit tests and full suite.** Expected: pool-leak test passes; the others pass after Task 3.
- [ ] **Step 6: Commit** — `git commit -m "Apply tenant setting per transaction via session hook"`

---

### Task 3: Policies on every clinic table

**Files:**
- Create: `services/api/alembic/versions/0014_row_level_security.py`
- Modify: repositories that look up rows before the clinic is known (see below)
- Test: `services/api/tests/api/test_rls_isolation.py`

**Interfaces:**
- Consumes: `set_tenant`, `set_user` from Task 2.
- Tables with the standard policy: `appointment_reminders`, `appointment_status_history`, `appointments`, `availability_exceptions`, `conversations`, `customers`, `doctor_grants`, `knowledge_chunks`, `knowledge_documents`, `locations`, `membership_locations`, `messages`, `organization_mail_settings`, `receptionist_configs`, `services`, `staff`, `staff_availability`, `staff_locations`, `staff_services`.
- Tables that must be read before a clinic is known, each with a stated rule:
  - `organizations`: `SELECT` open (slug lookup, listing a user's clinics); `INSERT` open (registration); `UPDATE` and `DELETE` only where `id` equals the setting.
  - `memberships`: row visible if `organization_id` equals the clinic setting **or** `user_id` equals `app.user_id`.
  - `invitations`: row visible by clinic, or through a `SECURITY DEFINER` function `invitation_org(token_hash text) returns uuid` that accept-invite uses to learn the clinic first.
  - `patient_otps`, `patient_sessions`: clinic setting only; the portal sets the clinic from the slug before these are read, so a session from clinic A on clinic B's slug finds nothing.

- [ ] **Step 1: Write the failing test.** One parametrised test over every table above, built from `Base.metadata` so a new clinic table cannot be missed:

```python
@pytest.mark.parametrize("table", CLINIC_TABLES)
async def test_clinic_a_cannot_see_or_touch_clinic_b(table, two_clinics_with_rows):
    async with session_for(two_clinics_with_rows.a) as db:
        ids = (await db.execute(text(f"select organization_id from {table}"))).scalars().all()
        assert set(ids) <= {two_clinics_with_rows.a}
        n = (await db.execute(text(f"delete from {table} where organization_id = :b"),
                              {"b": two_clinics_with_rows.b})).rowcount
        assert n == 0

def test_every_organization_id_table_has_a_policy():
    ...  # query pg_policies; fail if a model table with organization_id is missing
```

Add `test_patient_session_from_clinic_a_is_useless_on_clinic_b` (Review Focus 2) and `test_invitation_accept_works_without_clinic_setting`.

- [ ] **Step 2: Run to verify they fail** (no policies yet).
- [ ] **Step 3: Write migration 0014** with `ENABLE` and `FORCE ROW LEVEL SECURITY`, the policies above, the `invitation_org` function, and an index on `organization_id` for each table that lacks one (check `pg_indexes` first; record any skipped with the reason). Downgrade drops policies, function, disables RLS.
- [ ] **Step 4: Adjust code paths that read before the clinic is known** (login lists memberships → call `set_user`; invitation accept → use `invitation_org` then `set_tenant`; patient sign-in → clinic from slug). Keep each change minimal.
- [ ] **Step 5: Run the full suite.** Expected: all 305 plus new tests pass. Every failure here is a real unscoped query or a missing `set_tenant`; fix the caller, never loosen a policy.
- [ ] **Step 6: Test the downgrade:** `alembic downgrade -1 && alembic upgrade head`.
- [ ] **Step 7: Commit** — `git commit -m "Add row-level security policies on clinic tables, migration 0014"`

---

### Task 4: Worker reads across clinics without a bypass

**Files:**
- Modify: `services/api/alembic/versions/0014_row_level_security.py` (add the function) or a new `0015`, `services/api/app/services/reminders.py`, `services/api/app/workers/settings.py`
- Test: `services/api/tests/api/test_reminders_rls.py`

**Interfaces:**
- Produces: SQL function `clinics_with_due_reminders(now timestamptz) returns setof uuid`, `SECURITY DEFINER`, `EXECUTE` granted to `receptionist_app` only. Python: `async def send_due_reminders(db: AsyncSession) -> int` now loops over those ids, calling `set_tenant` and processing one clinic per transaction.

- [ ] **Step 1: Write the failing test.** Two clinics each with a due reminder; run `send_due_reminders`; assert both are sent and that while processing clinic A no clinic B row was visible (assert via a spy on `set_tenant` call order).
- [ ] **Step 2: Run to verify it fails.**
- [ ] **Step 3: Implement the function and the loop.** The function returns ids only, no row data.
- [ ] **Step 4: Run the reminders tests and full suite.** Expected: pass; the 10 existing reminder tests unchanged.
- [ ] **Step 5: Commit** — `git commit -m "Let the reminder cron find due clinics through a narrow function"`

---

### Task 5: `audit_logs` table, model and writer

**Files:**
- Create: `services/api/alembic/versions/0015_audit_logs.py`, `services/api/app/models/audit.py`, `services/api/app/services/audit.py`
- Modify: `services/api/app/models/__init__.py`
- Test: `services/api/tests/api/test_audit_log_table.py`

**Interfaces:**
- Produces: `class ActorType(StrEnum): USER, PATIENT, AI, SYSTEM`; `async def record_audit(db: AsyncSession, *, action: str, entity_type: str, entity_id: uuid.UUID | None, actor_type: ActorType, actor_id: uuid.UUID | None = None, summary: dict[str, Any] | None = None, request: Request | None = None) -> None` — adds the row with the clinic from the current tenant setting, ip, user agent and request id from `request` when given, and strips any key named in a deny list (`password`, `token`, `code`, `secret`, `key`, `body`, `content`) from `summary`.
- Table columns follow the spec: id, organization_id, occurred_at, actor_type, actor_id, action, entity_type, entity_id, summary (JSONB), ip, user_agent, request_id. Index on `(organization_id, occurred_at desc)`. Standard clinic policy. Grants: `SELECT, INSERT` only.

- [ ] **Step 1: Write the failing tests**

```python
async def test_app_role_cannot_update_or_delete_audit_rows(audit_row):
    async with session_for(audit_row.org) as db:
        with pytest.raises(ProgrammingError):
            await db.execute(text("update audit_logs set action = 'x'"))

async def test_rolled_back_change_leaves_no_audit_row(...): ...
async def test_summary_drops_secret_keys():
    # record_audit(..., summary={"password": "p", "name": "n"}) -> stored {"name": "n"}
async def test_audit_rows_are_clinic_scoped(...): ...
```

- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Write migration 0015, the model and `record_audit`.** The migration revokes `UPDATE`, `DELETE`, `TRUNCATE` from `receptionist_app` after the blanket default grant.
- [ ] **Step 4: Run tests and `alembic downgrade -1 && upgrade head`.**
- [ ] **Step 5: Commit** — `git commit -m "Add append-only audit_logs table and writer, migration 0015"`

---

### Task 6: Record events — sign-in, members, appointments, patients, hand-offs

**Files:**
- Modify: auth endpoints/services, organization member/invitation endpoints, appointment use cases, patient (customer) endpoints, conversation hand-off service
- Test: `services/api/tests/api/test_audit_events.py`

**Interfaces:**
- Consumes: `record_audit`, `ActorType`.
- Action names (fixed here so tests and screen agree): `auth.login`, `auth.login_failed`, `auth.locked`, `auth.logout`, `auth.password_reset`, `auth.email_verified`; `invitation.sent`, `invitation.accepted`, `invitation.revoked`; `member.role_changed`, `member.access_changed`, `member.removed`; `appointment.created`, `appointment.rescheduled`, `appointment.cancelled`, `appointment.status_changed`; `patient.created`, `patient.updated`, `patient.viewed`; `handoff.raised`, `handoff.taken_over`, `handoff.closed`.
- `audit_logs.organization_id` stays NOT NULL. Sign-in events (`auth.*`) act on platform-wide users, so they are written once per clinic the user belongs to (fan-out), with `set_tenant` applied for each. A user with no clinic, or an unknown email, writes nothing (also avoids an enumeration oracle).
- `auth.login_failed` and `auth.locked` are written in their own independently committed transaction, because the request that raises the 401 rolls back. This is the one stated exception to "same transaction as the change"; `record_audit` gets a keyword `independent: bool = False` that opens a separate session for it.
- `patient.viewed` is logged for staff users only. AI and patient reads of a record are not logged (they would flood the log); AI and patient *changes* are.
- Clinic admins are organization-wide, so the audit log is not filtered by branch; branch admins get 403.

- [ ] **Step 1: Write failing tests.** One per action: perform the action through the API, then read `audit_logs` as that clinic and assert action, entity, actor type and actor id. Include:
  - `test_ai_booking_is_audited_with_actor_ai` and `test_patient_cancel_is_audited_with_actor_patient` (Review Focus 4).
  - `test_failed_login_for_unknown_email_writes_nothing`.
  - `test_plain_patient_list_is_not_audited` (only single-record view is).
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Add `record_audit` calls** in the service or use-case layer next to each change, inside its transaction. Pass `request` where available.
- [ ] **Step 4: Run the full suite.** Expected: all pass.
- [ ] **Step 5: Commit** — `git commit -m "Audit sign-in, member, appointment, patient and hand-off events"`

---

### Task 7: Record events — settings, content, mail account

**Files:**
- Modify: organization, location, service, staff, schedule, receptionist config, mail settings and knowledge endpoints/services
- Test: `services/api/tests/api/test_audit_settings_events.py`

**Interfaces:**
- Action names: `organization.updated`, `location.created|updated|deactivated`, `service.created|updated|deleted`, `staff.created|updated|deleted`, `schedule.updated`, `receptionist.updated`, `mail_settings.updated`, `mail_settings.removed`, `knowledge.created|updated|deleted`.
- Summary holds changed field **names** (and old/new values only for non-secret scalar fields). Knowledge: title and id only, never content.

- [ ] **Step 1: Write failing tests**, including `test_mail_password_change_audited_without_secret`: change the SMTP password, then assert the stored summary lists `password` as a changed field name only and that neither the plaintext nor the stored ciphertext appears anywhere in the row's JSON (Review Focus 5). Also `test_knowledge_audit_has_no_content`.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Add `record_audit` calls.**
- [ ] **Step 4: Run the full suite.**
- [ ] **Step 5: Commit** — `git commit -m "Audit settings, content and mail account changes"`

---

### Task 8: Audit log API

**Files:**
- Create: `services/api/app/api/v1/endpoints/audit.py`, `services/api/app/schemas/audit.py`
- Modify: `services/api/app/api/v1/router.py`, `services/api/app/core/permissions.py`
- Test: `services/api/tests/api/test_audit_api.py`

**Interfaces:**
- Produces: `GET /organizations/me/audit-logs?from=&to=&actor_id=&action=&entity_type=&entity_id=&cursor=&limit=` → `{items: AuditLogOut[], next_cursor: str | None}`, newest first, `limit` default 50 max 200. New permission `Permission.AUDIT_READ` granted to owner and clinic admin only.
- `AuditLogOut`: id, occurred_at, actor_type, actor_id, actor_name (resolved for users, null otherwise), action, entity_type, entity_id, summary, ip.

- [ ] **Step 1: Write failing tests:** owner and clinic admin get 200; branch admin, receptionist and doctor get 403; each filter narrows results; clinic B's rows never appear for clinic A's owner; cursor paging returns every row once.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Implement the endpoint and permission.**
- [ ] **Step 4: Run tests and full suite.**
- [ ] **Step 5: Commit** — `git commit -m "Add audit log read API for owners and clinic admins"`

---

### Task 9: Settings > Audit log screen

**Files:**
- Create: `apps/web/` audit log page and table component following the existing Settings screens (path found by looking at how Settings > Email is mounted); Playwright spec beside the existing ones
- Test: `apps/web` Playwright (`npm run e2e`)

- [ ] **Step 1: Write the failing Playwright tests:** an owner sees the list after creating a service; filtering by action narrows it; a receptionist does not see the menu entry and gets a "no access" state at the URL.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Build the page:** read-only table (time, who, action, what, details), filters for date range, actor and action, "load more" using `next_cursor`. Match existing Settings styling and the light/dark theme.
- [ ] **Step 4: Run `npm run lint`, `tsc`, `npm run e2e`.** Expected: pass.
- [ ] **Step 5: Check it in a browser** (owner and receptionist) and note findings.
- [ ] **Step 6: Commit** — `git commit -m "Add Settings audit log screen"`

---

### Task 10: Gate — security review and docs

**Files:**
- Modify: `docs/TESTING.md`, `docs/SECURITY.md`, `docs/DEVELOPMENT_PLAN.md`, `COMMANDS.md`, `docs/DATABASE_SCHEMA.md`

- [ ] **Step 1: Run everything:** full backend suite, `ruff`, `mypy`, `alembic check`, then `alembic downgrade base` and `upgrade head` once on a scratch database. Record exact counts.
- [ ] **Step 2: Attacker review** per `docs/SECURITY.md`: try to read another clinic by (a) a route that skips `get_tenant_context`, (b) a spoofed `X-Organization-Id`, (c) a raw query without a filter, (d) a pooled connection after another clinic's request, (e) editing or deleting an audit row. Each finding becomes a failing test first, then a fix.
- [ ] **Step 3: Update docs:** TESTING results; SECURITY review log; DEVELOPMENT_PLAN module rows (RLS, Audit log), change log, and the "Postgres RLS not added yet" and "Audit log entries" items; DATABASE_SCHEMA for `audit_logs` and the policies; COMMANDS for the new env vars; list known limits (superuser/owner can still alter audit rows; no retention or export).
- [ ] **Step 4: Commit** — `git commit -m "Log RLS and audit log results, update plan and security docs"`

---

## Self-review notes

- Spec coverage: restricted role (T1), policies (T3), setting (T2), worker (T4), audit table and append-only (T5), event list (T6, T7), read API and RBAC (T8), screen (T9), tests/docs/downgrade (T10). The spec's "index check" is Task 3 Step 3.
- The event list in the spec includes "login, failed login, lockout, password reset, verification" (T6), "role/access/member changes, invitations" (T6), "appointment lifecycle" (T6), "patient record view/edit" (T6), "hand-offs" (T6), "settings, locations, services, staff, schedules, receptionist config, mail account, knowledge base" (T7). Covered.
- Open until the reviewer reports: the answer to any question about `organizations` being world-readable (Task 3), and whether failed sign-in for a known email should be audited (decided in Task 6 as yes, only when the account exists).
