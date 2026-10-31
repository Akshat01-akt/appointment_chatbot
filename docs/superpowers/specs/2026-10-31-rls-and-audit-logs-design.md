# Row-level security and audit logs — design

Date: 2026-10-31. Status: draft for approval. Branch: `clinic-roles-access`.

## Intent and why

Tenant isolation today lives only in application code (`TenantContext` and tenant-scoped repositories). One forgotten filter in any query leaks one clinic's patients, appointments or conversations to another. The database enforces nothing. Row-level security (RLS) makes the database refuse cross-clinic access even when the app is wrong. This is the "Postgres RLS not added yet" gap in `docs/DEVELOPMENT_PLAN.md`.

There is also no audit trail. A clinic owner cannot answer "who cancelled this appointment" or "who changed this person's access", and we cannot investigate incidents. The plan lists "Audit log entries" as open.

This is the first of five pieces of work, done before more tables are added (doctor-type masters, notifications, voice), so every later table is built under both rules.

## Goals

- A query run for clinic A can never read, insert, update or delete clinic B's rows, even if the application query has no clinic filter.
- A missing tenant setting returns no rows and writes nothing. It never returns everything.
- An append-only audit log of security-relevant and patient-affecting events, written in the same transaction as the change.
- Owners and clinic admins can read their own clinic's audit log in the dashboard.
- Every tenant table has a test proving cross-clinic reads and writes fail.

## Non-goals

- RLS or audit on platform-wide tables (`users`, `sessions`, email tokens). They are not clinic-owned; access stays app-controlled.
- Platform-admin tooling and cross-clinic reporting (a later phase).
- Tamper-proofing against a database superuser or the migration owner. The audit log is append-only for the app role only.
- Exporting or retaining audit logs beyond the table (no SIEM, no retention job yet).
- Salon or other organization types.

## Anti-goals (failure even if tests pass)

- RLS that does nothing because the app still connects as the table owner or a superuser.
- A "bypass" switch that ends up used by ordinary request code.
- Audit rows holding passwords, one-time codes, session tokens, API keys, or message or document bodies.
- Slower requests from a policy that cannot use an index on `organization_id`.

## Constraints

- Postgres 16 with pgvector, SQLAlchemy 2 async, Alembic. Every change is a migration with a tested downgrade.
- CLAUDE.md module protocol: tests run and logged in `docs/TESTING.md`, status updated in `docs/DEVELOPMENT_PLAN.md`, findings in `docs/SECURITY.md`, `COMMANDS.md` updated if any command, port or env var changes.
- Existing tests (305 backend) must keep passing.

## Decided design

### RLS

1. **Restricted role.** A migration creates a database role `receptionist_app`: not a superuser, no `BYPASSRLS`, owns no tables, cannot change schema, with only the table privileges it needs. The API and worker connect as this role. Alembic keeps using the owner role. Both URLs are configuration.
2. **Policies.** Every table that has `organization_id` gets `ENABLE` and `FORCE ROW LEVEL SECURITY` and one policy covering all commands: `USING` and `WITH CHECK` of `organization_id = nullif(current_setting('app.org_id', true), '')::uuid`. An unset setting yields NULL, so no row matches.
3. **Setting the clinic.** The setting is applied per transaction with `set_config('app.org_id', <id>, true)`:
   - Authenticated routes: set from `TenantContext` once the clinic is resolved.
   - Public portal and chat routes: the clinic is resolved from its slug (the `organizations` table is readable by slug for this purpose), then the setting is applied.
   - The setting must be re-applied on every transaction, including after a commit inside a request.
4. **Worker.** Reminder and similar cron jobs need to find work across clinics. They get a narrow, named function (a `SECURITY DEFINER` function or equivalent) that returns only the clinic ids with due work, then handle each clinic with the setting applied. No blanket bypass role for request code.
5. **Child tables without `organization_id`.** If any tenant-owned table lacks the column, it gets policy through its parent, or the column is added. The builder lists these during planning.
6. **Index check.** Each tenant table has an index that leads with, or includes, `organization_id`, or the builder records why not.

### Audit log

- Table `audit_logs`: id, `organization_id` (RLS applies), occurred_at, actor type (`user`, `patient`, `ai`, `system`), actor id, action (stable dotted name, e.g. `appointment.cancelled`), entity type and id, a small JSON summary of what changed (field names and old/new values for non-secret fields), ip, user agent, request id.
- **Append-only:** `receptionist_app` has `INSERT` and `SELECT` only. No `UPDATE`, `DELETE` or `TRUNCATE`. Enforced by privileges, and tested.
- **Same transaction:** audit rows are written through one helper used inside the unit of work that makes the change, so a rolled-back change leaves no audit row and a committed change always has one.
- **Events recorded:**
  - Sign-in, failed sign-in, account lock, logout, password reset and email verification.
  - Invitation sent, accepted or revoked; member role, access scope or branch change; member removal.
  - Appointment create, reschedule, cancel and status change, by staff, patient or the AI.
  - Patient record create, edit and view.
  - Conversation hand-off raised, taken over and closed.
  - Changes to organization settings, locations, services, staff and schedules, receptionist configuration, mail account settings (never the password), and the knowledge base (add, edit, delete; never the content).
- **Never stored:** passwords, codes, tokens, keys, message text, document text.
- **Reading:** `GET` list endpoint, paginated, filters for date range, actor, action and entity. Allowed for owner and clinic admin only. Dashboard screen Settings > Audit log, read-only.

## Left to the builder

- The exact list of tables and which of them need a policy through a parent.
- Names of the audit action strings beyond the examples, and the shape of the JSON summary.
- How to wire the tenant setting into the session so no code path can forget it (for example in the session dependency or a SQLAlchemy event).
- The worker's cross-clinic lookup mechanism.
- Test fixture changes so tests run as the restricted role.
- Page design for the audit log screen, following the existing Settings screens.

## Calls made by me (not the user), for review

- Policy keys on a transaction-local setting rather than a per-clinic database role.
- Audit read access: owner and clinic admin only.
- Patient record "view" is audited; plain list views are not (to keep the log useful).
- Downgrade is tested, which earlier role migrations did not do.

## Done means

- All new and existing backend tests pass; ruff, mypy and `alembic check` clean; downgrade then upgrade works.
- A test per tenant table shows clinic A cannot read or write clinic B's rows with the application filter removed, and that an unset setting returns nothing.
- A test shows the app role cannot update or delete `audit_logs`.
- The browser check of the audit log screen is done.
- Results logged in `docs/TESTING.md` and `docs/SECURITY.md`; `docs/DEVELOPMENT_PLAN.md` and `COMMANDS.md` updated.
