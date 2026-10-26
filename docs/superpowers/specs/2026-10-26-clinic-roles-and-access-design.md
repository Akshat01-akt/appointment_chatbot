# Clinic roles, branches and doctor-linked access — design

Part 1 of the clinic pivot. Date: 2026-10-26.

## Intent
The product is for doctors and clinics in India to manage patient bookings. An organization is a clinic business (one doctor's practice or a hospital group) with one or more branches and several doctors. The product must work the way doctors work: each doctor owns their calendar, and reception staff act only for the doctors they are authorized for. This part makes access control match that. Later parts build on it: (2) patients, consent and clinical records, (3) appointment types, (4) reminders, (5) AI receptionist hardening, then the widget and public booking page.

## Goals
- Roles: **owner**, **clinic admin**, **branch admin**, **doctor**, **receptionist**.
- A doctor's login is linked to exactly one doctor (staff) profile. A doctor sees and manages only their own calendar and appointments, and edits their own hours, breaks and time off.
- A receptionist belongs to one or more branches and has an explicit grant list of doctors. They can see and book only for granted doctors, at branches they belong to. No grants means no access.
- Branches are the existing locations, extended with contact details. An organization can have many.
- A doctor can work at several branches. Weekly hours say which branch on which day.
- Every appointment belongs to a branch.
- All of this is enforced in the backend on every appointment, calendar and AI-tool path. The UI only hides what is off-limits.
- Role, grant and branch-assignment changes are written to an audit log.

## Non-goals
- Patient profiles, consent, clinical records (part 2).
- Appointment types, reminders, widget, public booking (later parts).
- Postgres row-level security, 2FA, SSO.
- Per-branch billing.

## Anti-goals
- A receptionist, doctor or branch admin can never reach another doctor's or branch's data by guessing an ID.
- No silent privilege growth: a role change or removal takes effect on the user's next request.
- The last owner cannot be removed or demoted.

## Decisions (as the user decided them)
- India-first, many clinics (branches) under one organization.
- Doctors are the primary users; doctor needs drive the design.
- Build order: access → patients → appointment types → reminders → AI → widget.

## Calls I made (please check)
- Roles replace the current four (owner, admin, receptionist_manager, staff). Mapping: admin → clinic admin, staff → doctor if linked else receptionist with no grants, receptionist_manager → branch admin.
- Doctors can work at multiple branches, with a branch set per weekly availability interval; a single-branch doctor is the simple case.
- Branch admin manages receptionists, doctor-to-branch assignment and grants within their branches only. Clinic admin and owner manage everything. Only the owner can transfer ownership.
- A doctor sees only their own appointments. An admin can grant another doctor access to a calendar (e.g. a covering colleague) using the same grant list.
- Existing demo/test data may be migrated to a default branch and the new roles; there is no production data yet.
- Audit log is a simple append-only table (actor, action, target, before/after, time), readable by clinic admins.

## Further calls (from the builder check)
- **Solo doctor.** Each membership has one role, but the link to a doctor profile is separate and optional. An owner or clinic admin can also be linked to a doctor profile, so a solo doctor is one owner who is also a doctor, seeing their own calendar and managing everything.
- **Existing staff rows.** No user-to-staff link exists today, so it is a new nullable, unique link from membership to staff profile. Existing staff rows remain doctor profiles without logins. Existing "staff" logins become receptionists with no grants until an admin links or grants them.
- **Grant levels.** One level. A grant lets a receptionist (or a covering doctor) view, book, reschedule and cancel for that doctor. Editing a doctor's hours, breaks or time off needs the doctor or an admin.
- **Doctor visibility.** A doctor sees colleagues' names and branches in lists but not their appointments or patients, unless granted. A doctor can create appointments on their own calendar.
- **Branch on a booking.** The branch comes from the chosen slot, since availability is per branch and day. AI tools do not take a branch argument. A doctor's availability intervals cannot overlap across branches.
- **Sessions.** Auth is server-side sessions and the role is read from the database on each request, so changes apply immediately. Tests cover a removed member with a live session.
- **Branch admin scope.** A branch admin manages only their own branches. For a doctor at several branches, they edit only that branch's hours and grant only within their branches. Grants are limited to branches the receptionist belongs to.
- **Removals.** Removing a doctor from a branch, deactivating a branch, or unlinking a login is blocked while future appointments exist there, with a clear error. Past appointments are kept.
- **Audit and races.** The audit log also covers login-linking and branch contact edits. Owner demotion or removal is serialized with a row lock so the last owner cannot be removed by concurrent requests.

## Constraints
- Existing stack: FastAPI, async SQLAlchemy, Alembic, Postgres, Next.js dashboard in `apps/web`.
- Existing double-booking protection (exclusion constraint, advisory locks) must keep working, per doctor.
- Every change follows the module protocol in CLAUDE.md: tests run and logged, docs updated, a security-gate review for the phase.
- Tests include attacker cases: cross-branch, cross-doctor, ungranted receptionist, revoked grant, removed member with a live session.

## Left to the builder
Table and column names, permission naming, migration steps, how the dashboard presents branch and doctor switchers, API shapes, and how grant checks are shared across the REST API and the AI tools.
