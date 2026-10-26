# Clinic Roles, Branches and Doctor-Linked Access Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the generic roles with owner / clinic admin / branch admin / doctor / receptionist, add branches, doctor-login links and receptionist doctor-grants, and enforce them on every appointment, calendar and staff path.

**Architecture:** One `AccessScope` value (computed per request from the membership row, never from the client) states which doctors (`staff_ids`) and branches (`location_ids`) the caller may touch; `None` means unrestricted. Endpoints and repositories filter by it; a pure permission matrix still gates the action type. Branches are the existing `locations`; availability intervals and appointments gain a `location_id`. Changes to roles, grants, links and branch assignments go to an append-only `audit_log`.

**Tech Stack:** FastAPI, async SQLAlchemy 2, Alembic, Postgres, pytest (+ httpx), Next.js 16 dashboard in `apps/web`.

**Spec:** `docs/superpowers/specs/2026-10-26-clinic-roles-and-access-design.md`

## Global Constraints

- Roles are exactly: `owner`, `clinic_admin`, `branch_admin`, `doctor`, `receptionist`. One role per membership.
- Role is read from the database on every request (server-side sessions); no role is cached in a token.
- Grants have one level: view, book, reschedule and cancel for a doctor. Editing hours/breaks/time off needs the doctor themself, a branch admin for their branch, or a clinic admin/owner.
- A receptionist's reach = granted doctors ∩ branches they belong to. No grants = no access.
- A doctor's availability intervals cannot overlap across branches. An appointment's branch comes from the chosen slot; AI tools take no branch argument.
- Removing a doctor from a branch, deactivating a branch, unlinking a login, or demoting/removing the last owner is refused (409) while it would break the rule below it: future `confirmed` appointments exist there, or the member is the last owner.
- Every tenant-owned query filters by `organization_id`. Cross-tenant and out-of-scope IDs return the same 404 as missing ones.
- Python style follows the repo: `ruff`, `mypy` clean; repository classes take `org_id` first; errors via `AppError(status, code, message)`.
- No git commits are made by this plan (the repo has no commits; the Phase 1 checkpoint awaits the user's go-ahead). Tick steps only after the command's output is seen.
- Per CLAUDE.md, finishing this part includes: tests logged in `docs/TESTING.md`; `docs/DEVELOPMENT_PLAN.md`, `DATABASE_SCHEMA.md`, `API_SPECIFICATION.md`, `SECURITY.md` updated; `COMMANDS.md` only if a command changed.

## Review Focus

- Receptionist with zero grants calls list/get/create/cancel on appointments → empty list / 404, never 403-with-data or a leak. (Task 5)
- Grant revoked while the receptionist's session is live → next request sees it. (Task 5)
- Guessing an appointment/staff/location ID from another branch or another organization → identical 404. (Tasks 5, 6)
- Member demoted or removed with a live session → next request reflects it. (Task 7)
- Two concurrent demotions of the last two owners → exactly one succeeds. (Task 7)
- Doctor hours that overlap across two branches, or end up on a branch the doctor isn't assigned to → 422. (Task 4)

---

### Task 1: Roles, permissions, and the role migration

**Files:**
- Modify: `services/api/app/core/permissions.py`
- Create: `services/api/alembic/versions/0006_clinic_roles_and_branches.py` (started here; extended in Tasks 2–3 by editing the same revision before first run on a shared DB)
- Modify: `services/api/tests/unit/test_permissions.py`, `tests/security/test_rbac_and_invitations.py`, `tests/api/test_services_and_staff.py` (role names)
- Test: `services/api/tests/unit/test_permissions.py`

**Interfaces:**
- Produces: `Role` = {OWNER, CLINIC_ADMIN, BRANCH_ADMIN, DOCTOR, RECEPTIONIST} (values lower snake). New `Permission` members: `ACCESS_MANAGE = "access:manage"` (links, grants, branch assignments, role changes), `AUDIT_READ = "audit:read"`, `STAFF_WRITE_OWN = "staff:write_own"`. `has_permission(role, permission) -> bool` unchanged.

- [ ] **Step 1: Write the failing tests** in `tests/unit/test_permissions.py`: owner and clinic_admin hold every `Permission`; receptionist has `APPOINTMENTS_WRITE` and `CUSTOMERS_READ` but not `STAFF_WRITE`, `MEMBERS_INVITE`, `ACCESS_MANAGE`; doctor has `STAFF_WRITE_OWN`, `APPOINTMENTS_WRITE` but not `STAFF_WRITE`, `MEMBERS_READ`, `AUDIT_READ`; branch_admin has `STAFF_WRITE`, `MEMBERS_INVITE`, `ACCESS_MANAGE`, `MEMBERS_READ` but not `ORGANIZATION_WRITE`, `LOCATIONS_WRITE`, `AUDIT_READ`; only owner/clinic_admin hold `AUDIT_READ`.
- [ ] **Step 2: Run** `cd services/api && pytest tests/unit/test_permissions.py -q` → FAIL (new names missing).
- [ ] **Step 3: Implement** the new `Role`, `Permission` additions and `ROLE_PERMISSIONS` matrix per the Step 1 table (branch_admin also: ORGANIZATION_READ, LOCATIONS_READ, SERVICES_READ, STAFF_READ, APPOINTMENTS_*, CUSTOMERS_READ, KNOWLEDGE_*, RECEPTIONIST_READ, CONVERSATIONS_*; doctor/receptionist read sets as in the old `STAFF` role plus the items above and CONVERSATIONS_READ/WRITE for receptionist).
- [ ] **Step 4: Migration `0006` (part 1).** In `upgrade()`: `UPDATE memberships SET role = 'CLINIC_ADMIN' WHERE role='ADMIN'`, `'BRANCH_ADMIN'` for `RECEPTIONIST_MANAGER`, `'RECEPTIONIST'` for `STAFF`; same three updates on `invitations.role`. (Enum stores member *names*, uppercase, non-native.) `downgrade()` maps back (`DOCTOR`/`BRANCH_ADMIN`→ as nearest old role: doctor→STAFF, receptionist→STAFF, branch_admin→RECEPTIONIST_MANAGER, clinic_admin→ADMIN).
- [ ] **Step 5:** Update role literals in the three existing test files (`"admin"`→`"clinic_admin"`, `"receptionist_manager"`→`"branch_admin"`, `"staff"`→`"receptionist"`), and any expectation that a plain staff login "sees all appointments" to assert zero grants → empty. Run `pytest -q` (whole suite) → note which fail; failures should be only role-name or scope expectations. Fix those tests, not the code, unless a real regression.
- [ ] **Step 6: Verify** `pytest tests/unit -q` PASS; `ruff check . && mypy app` clean.

### Task 2: Branches (locations), branch membership, doctor-branch assignment

**Files:**
- Modify: `app/models/location.py` (add `phone: str|None`, `email: str|None`, `is_active: bool` default true), `app/models/scheduling.py` (add `StaffLocation`), `app/models/organization.py` (add `MembershipLocation`), `app/models/__init__.py`, migration `0006`
- Modify: `app/services/auth.py` (registration creates the default branch), `app/schemas/location.py`, `app/api/v1/endpoints/locations.py`, `app/repositories/locations.py`
- Test: `tests/api/test_branches.py`

**Interfaces:**
- Produces tables: `staff_locations(staff_id, location_id, organization_id)` PK (staff_id, location_id); `membership_locations(membership_id, location_id, organization_id)` PK likewise. `LocationRepository.default_for_org(org_id) -> Location | None` (the sole active branch, else None), `LocationRepository.list_active(org_id)`. `LocationOut` gains `phone, email, is_active`.
- Migration backfill: every organization with no location gets "Main" branch (org timezone); every staff row is assigned to every location of its org; every branch_admin membership gets all locations of its org.

- [ ] **Step 1: Write failing tests** (`test_branches.py`): registering with an organization name creates exactly one branch named "Main" with the org timezone; owner can create a second branch with phone/email; branch fields update; deleting a branch with appointments is refused 409 `branch_in_use`; deactivating a branch (`PATCH is_active=false`) with future confirmed appointments is refused 409 `branch_has_bookings`, and succeeds when none.
- [ ] **Step 2: Run** `pytest tests/api/test_branches.py -q` → FAIL.
- [ ] **Step 3: Implement** models + migration 0006 part 2 (tables, columns, backfill as above) + registration default branch + endpoint/schema changes. `LocationUpdate` allows `is_active`. The future-booking check queries `appointments.location_id` (column added in Task 4; until then guard the check behind that column existing — implement the check in Task 4 and keep Step 1's two refusal tests marked `xfail(strict=True)` until then).
- [ ] **Step 4: Run** the new tests + `pytest -q` → PASS (xfails expected). `alembic upgrade head`, `alembic downgrade 0005`, `alembic upgrade head`, and the drift check used in the repo (see `COMMANDS.md`) all succeed.

### Task 3: Doctor login link and receptionist grants

**Files:**
- Modify: `app/models/organization.py` (`Membership.staff_id: UUID|None`, FK `staff.id` ON DELETE SET NULL, unique where not null), new model `DoctorGrant(membership_id, staff_id, organization_id)` PK (membership_id, staff_id) in `app/models/organization.py`, migration `0006`
- Create: `app/services/access.py`, `app/repositories/access.py`
- Test: `tests/unit/test_access_scope.py`

**Interfaces:**
- Produces in `app/services/access.py`:
  - `@dataclass(frozen=True) class AccessScope: staff_ids: frozenset[UUID] | None; location_ids: frozenset[UUID] | None; own_staff_id: UUID | None` with methods `allows_staff(staff_id) -> bool`, `allows_location(location_id) -> bool`, `allows_appointment(staff_id, location_id) -> bool` (both must pass), `is_unrestricted` property.
  - `async def build_scope(db, org_id, membership, role) -> AccessScope`: owner/clinic_admin → `(None, None, own_staff_id)`; branch_admin → `(None, its membership_locations, own)`; doctor → `({own_staff_id} ∪ grants, None, own)` (empty set if unlinked); receptionist → `(grants, its membership_locations, None)`.
- `TenantContext` gains `membership_id: UUID`, `scope: AccessScope`; `get_tenant_context` builds it from the freshly loaded membership each request.

- [ ] **Step 1: Write failing unit tests** for `AccessScope`: unrestricted allows anything; empty `staff_ids` allows nothing; receptionist scope requires both staff and location to match; doctor with `staff_ids={own}` allows own at any location.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** the dataclass, `build_scope`, repository (`grants_for(membership_id)`, `locations_for(membership_id)`), model/migration changes, and `TenantContext` wiring in `app/dependencies/auth.py`.
- [ ] **Step 4: Run** `pytest tests/unit/test_access_scope.py -q` PASS and `pytest -q` still green (owner flows unaffected).

### Task 4: Branch-aware availability and appointments

**Files:**
- Modify: `app/models/scheduling.py` (`StaffAvailability.location_id` FK), `app/models/booking.py` (`Appointment.location_id` FK RESTRICT, indexed), migration `0006` (backfill availability and appointments to the org's first branch)
- Modify: `app/services/availability.py` (`WorkingInterval.location_id`, `Slot.location_id`), `app/services/scheduling.py`, `app/services/appointments.py`, `app/schemas/scheduling.py` (`AvailabilityRule.location_id: UUID|None`; `SlotOut.location_id`), `app/schemas/appointment.py` (`AppointmentOut.location_id, location_name`), `app/api/v1/endpoints/staff.py` (`replace_weekly_hours`), `app/api/v1/endpoints/locations.py` (the two refusal checks from Task 2)
- Test: `tests/unit/test_availability_engine.py` (extend), `tests/api/test_branch_availability.py`

**Interfaces:**
- Consumes: `LocationRepository.default_for_org`, `staff_locations`.
- Produces: slot objects carry `location_id`; `AppointmentService.create/reschedule` set `appointment.location_id` from the matched slot. `replace_weekly_hours` rules: `location_id` omitted → the org's sole active branch, else 422 `branch_required`; location must be in the doctor's `staff_locations` and active (422 `staff_not_at_branch`); overlapping intervals on the same weekday across branches → 422 `overlapping_hours`. New endpoints: `GET/PUT /staff/{id}/locations` (list/replace branch assignment, `ACCESS_MANAGE`; removing a branch with future confirmed appointments there → 409 `staff_has_bookings`).

- [ ] **Step 1: Write failing tests:** engine returns slots tagged with the interval's branch; two doctors-at-two-branches case: Monday 09–13 at branch A and 14–18 at branch B yields slots with the right `location_id` each; API: hours with overlapping A/B intervals → 422; hours at an unassigned branch → 422; booking at a B slot stores `location_id=B`; the two `xfail` refusal tests from Task 2 now pass (remove the marker); un-assigning a doctor from a branch with a future booking → 409.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** per Interfaces. The exclusion constraint stays per `staff_id`, so cross-branch double booking is already impossible.
- [ ] **Step 4: Run** `pytest tests/unit tests/api tests/integration -q` (concurrency tests included) → PASS; then `pytest tests/integration/test_booking_concurrency.py -q` 5 times in a loop, all PASS.

### Task 5: Enforce scope on appointments, availability, customers

**Files:**
- Modify: `app/api/v1/endpoints/appointments.py`, `app/repositories/appointments.py` (`search(..., scope)`; `get(..., scope)`), `app/services/appointments.py` (`create`/`reschedule`/`cancel` accept `scope: AccessScope | None`; staff-actor calls pass `ctx.scope`)
- Modify: `app/api/v1/endpoints/appointments.py` customers list: only customers with at least one appointment in scope for restricted roles
- Test: `tests/security/test_scope_appointments.py`

**Interfaces:**
- Consumes: `TenantContext.scope`, `AccessScope.allows_*`.
- Produces: out-of-scope appointment/staff IDs behave as missing (404 `not_found`); `/availability` for a restricted caller returns only in-scope doctors' slots and 404 for an out-of-scope `staff_id`; `POST /appointments` with out-of-scope `staff_id` or whose chosen slot is out of scope → 404/409 `slot_unavailable` (never books); auto-assignment (no `staff_id`) picks only among in-scope doctors for staff actors. Public/AI paths (`Actor.CUSTOMER`) pass `scope=None`.

- [ ] **Step 1: Write failing security tests** (fixtures: owner makes branches A,B; doctors D1 (A), D2 (B); patient bookings on each; users: receptionist R1 with grant D1 at A, receptionist R0 with no grants, doctor D1-login linked to D1, branch_admin for A): R0 list → `[]`, get/cancel/reschedule D1's appointment → 404; R1 sees only D1@A; R1 cannot book D2 (404) nor see D2's slots; doctor login sees only own; doctor given a grant on D2 sees D2; branch_admin(A) sees A not B; after the owner revokes R1's grant the next call by R1 (same session) returns `[]`; a user from another organization gets the identical 404 body for a real ID and a random UUID.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** scope filtering in repository queries (SQL `WHERE`, not post-filtering) and service checks.
- [ ] **Step 4: Run** `pytest tests/security tests/api -q` PASS.

### Task 6: Enforce scope on staff and branch endpoints

**Files:**
- Modify: `app/api/v1/endpoints/staff.py`, `app/api/v1/endpoints/locations.py`, `app/repositories/scheduling.py`
- Test: `tests/security/test_scope_staff.py`

**Interfaces:**
- Produces: `GET /staff` returns names/title/branches for everyone with `STAFF_READ` (spec: doctors see colleagues' names); write paths (`PATCH`, `PUT availability`, exceptions, `/locations` assignment) allowed when: caller holds `STAFF_WRITE` and (unrestricted, or branch_admin acting only on intervals/assignments at their own `location_ids`), or caller holds `STAFF_WRITE_OWN` and `staff_id == scope.own_staff_id`. Otherwise 404 for out-of-scope doctors, 403 `forbidden` for in-scope-but-not-permitted. `GET /locations` returns only branches in scope for branch_admin/receptionist.

- [ ] **Step 1: Write failing tests:** doctor edits own hours/time off (200) but not a colleague's (403 if visible, as above); branch_admin(A) edits a multi-branch doctor's hours at A only — a PUT containing B intervals is 422/403 and leaves B intact; receptionist PUT hours → 403; `/locations` listing per role.
- [ ] **Step 2–4:** run → FAIL, implement, run `pytest tests/security tests/api -q` PASS.

### Task 7: Member management, audit log, last-owner safety

**Files:**
- Create: `app/models/audit.py` (`AuditLog`: id, organization_id, actor_user_id, action str, target_type, target_id, before JSONB, after JSONB, created_at; no update/delete endpoints), `app/services/audit.py` (`async def record(db, org_id, actor_id, action, target_type, target_id, before=None, after=None) -> None`), `app/services/members.py`, `app/api/v1/endpoints/members.py`, router registration, migration `0006`
- Modify: `app/services/organizations.py` (invite rules), `app/schemas/organization.py`
- Test: `tests/security/test_members_and_audit.py`

**Interfaces:**
- Produces endpoints (all `ACCESS_MANAGE` unless noted; branch_admin restricted to receptionists inside their own branches):
  - `GET /organizations/me/members` now returns `role`, `staff_id`, `location_ids`, `grant_staff_ids`.
  - `PATCH /organizations/me/members/{user_id}` body `{role?, staff_id?|null, location_ids?, grant_staff_ids?}`
  - `DELETE /organizations/me/members/{user_id}`
  - `GET /organizations/me/audit` (`AUDIT_READ`), newest first, paged by `limit` ≤ 200.
- Rules: only owner may grant/revoke `owner`; branch_admin may only create/modify `receptionist` members and only assign branches/doctors within their own branches; unlinking a login from a doctor profile (or removing that member) while the doctor has future confirmed appointments → 409 `doctor_has_bookings`, as the design requires. Demote/remove of an owner takes `SELECT … FOR UPDATE` on all the org's owner memberships, then refuses with 409 `last_owner` if it would leave zero. Invitations accept the new roles; invite payload may carry `staff_id`, `location_ids`, `grant_staff_ids`, applied on acceptance. Every change calls `audit.record`.

- [ ] **Step 1: Write failing tests:** role change takes effect on the user's next request with a live session (receptionist promoted to clinic_admin then sees all; demoted back then doesn't); removed member's next request → 403 `no_organization`; branch_admin cannot promote anyone or touch another branch's receptionist (404); last owner demote/remove → 409; two concurrent demotions of two owners (asyncio.gather, 10 repetitions) → exactly one 200 and one 409 each time; doctor-link uniqueness (one staff profile can't be linked to two users, 409 `staff_already_linked`); each action appears in `/audit` with before/after; receptionist and doctor get 403 on `/audit`.
- [ ] **Step 2–4:** run → FAIL, implement, run `pytest tests/security tests/api -q` PASS; repeat the concurrency test 10×.

### Task 8: AI and public paths stay correct under branches

**Files:**
- Modify: `app/ai/tools/definitions.py` (slot summaries may mention branch name; no branch argument), `app/api/v1/endpoints/public.py` if it builds `AppointmentService`
- Test: `tests/api/test_chat.py` (extend), `tests/security/test_chat_isolation.py`

- [ ] **Step 1: Write failing tests:** with two branches where one doctor works at each, the scripted-LLM flow offers slots from both, books a B slot, and the resulting appointment has `location_id=B`; a customer cannot book a slot of a deactivated branch; chat tools never filter by staff scope (they act as the customer actor).
- [ ] **Step 2–4:** run → FAIL, implement (surface `location_name` in `get_availability`/`prepare_booking` summaries), run `pytest tests/api/test_chat.py tests/security -q` PASS (repeat chat file 5×).

### Task 9: Dashboard — roles, branch and access management

**Files:**
- Modify: `apps/web/src/lib/types.ts`, `apps/web/src/lib/queries.ts`, `apps/web/src/components/dashboard/settings/team-section.tsx`, `apps/web/src/components/dashboard/settings/locations-section.tsx`, `apps/web/src/components/dashboard/staff/weekly-hours.tsx`, `apps/web/src/app/dashboard/settings/page.tsx`, `apps/web/src/app/dashboard/conversations/page.tsx`, `apps/web/src/app/dashboard/staff/page.tsx`, `apps/web/src/components/dashboard/nav.tsx` (role literals and `canWrite` helper)
- Create: `apps/web/src/components/dashboard/settings/member-access-dialog.tsx` (role select, link-to-doctor select, branches, granted doctors), `apps/web/src/components/dashboard/settings/audit-section.tsx`

- [ ] **Step 1:** Update role types/literals to the five new roles; fix every place the old literals are used (`grep -rn "receptionist_manager\|\"admin\"\|\"staff\"" apps/web/src`).
- [ ] **Step 2:** Team section: show role, linked doctor and branches; open `member-access-dialog` (PATCH member) for roles with `ACCESS_MANAGE`; invite form offers the new roles and the same optional fields.
- [ ] **Step 3:** Branch section: phone, email, active toggle; weekly hours editor gets a branch select per interval when the org has more than one branch, otherwise hidden.
- [ ] **Step 4:** Audit section visible to owner/clinic_admin only.
- [ ] **Step 5: Verify:** `cd apps/web && npm run lint && npx tsc --noEmit && npm run build` all succeed.
- [ ] **Step 6: Browser check** (Playwright MCP against the live stack, see `COMMANDS.md` for start-up): owner creates second branch, invites a receptionist, grants one doctor; receptionist logs in and sees only that doctor's calendar; screenshots not required, outcomes noted for TESTING.md.

### Task 10: Docs, phase gate and bookkeeping

**Files:**
- Modify: `docs/TESTING.md`, `docs/DEVELOPMENT_PLAN.md`, `docs/DATABASE_SCHEMA.md`, `docs/API_SPECIFICATION.md`, `docs/SECURITY.md`, `COMMANDS.md` (only if needed)

- [ ] **Step 1: Full suite:** `cd services/api && pytest -q` (record counts), `ruff check .`, `ruff format --check .`, `mypy app`, migration up/down/up and drift check; repeat `tests/integration` and `tests/security/test_members_and_audit.py` 5×.
- [ ] **Step 2: Attacker review** per `docs/SECURITY.md` for this part: privilege escalation via invite/role payloads, IDOR across branch/doctor/org, stale-session role use, mass-assignment on member PATCH, grant to a doctor in another org, audit-log tampering, header `X-Organization-ID` swaps. Each finding → failing test → fix. Log in SECURITY.md review log.
- [ ] **Step 3:** Record actual results in `docs/TESTING.md`; add module rows ("Clinic roles & branches", "Access grants & audit") to the module status table, tick the plan items (link staff login to profile, location-specific schedules, audit log, member role change/removal), add a change-log row, list known limitations (no Postgres RLS; grants are all-or-nothing per doctor; clinical data not yet separated — part 2).
- [ ] **Step 4:** Update DATABASE_SCHEMA (new tables/columns, migration 0006) and API_SPECIFICATION (new/changed endpoints, error codes `branch_required`, `staff_not_at_branch`, `overlapping_hours`, `branch_has_bookings`, `staff_has_bookings`, `doctor_has_bookings`, `last_owner`, `staff_already_linked`).
