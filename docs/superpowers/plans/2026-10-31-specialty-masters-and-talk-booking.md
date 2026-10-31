# Specialty masters and Talk-or-Type booking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let any kind of doctor register with a specialty, get starter services, and be booked by Maya, who routes a patient's need to a specialty, then a doctor, then a time, on a Talk-or-Type page.

**Architecture:** New reference tables (shared rows have `organization_id IS NULL`, private rows carry the clinic id) for specialties, starter services and qualifications. Staff gain one specialty and many qualifications. Maya gets two routing tools and server-side checks; the prompt and the directory carry the doctor's specialty wording and questions. The patient page becomes a Talk-or-Type hero that reuses the existing chat endpoint, with browser speech.

**Tech Stack:** FastAPI, SQLAlchemy 2 async, Alembic, Postgres, Next.js 16, Playwright, Web Speech API.

**Spec:** `docs/superpowers/specs/2026-10-31-specialty-masters-and-talk-booking-design.md`

## Global Constraints

- Next migration numbers: 0013 (masters tables), 0014 (seed), 0015 (staff links). The stashed restricted-role work is not part of this.
- Specialties (shared seed, exact): general physician, dentist, dermatologist, pediatrician, gynecologist, orthopedist, ENT, eye doctor, cardiologist, physiotherapist. 4–6 starter services each.
- Qualifications seed includes at least MBBS, BDS, MD, MS, DNB.
- One specialty per doctor (nullable); many qualifications per doctor.
- Starter services are copied, never linked: later master edits never change existing clinic services.
- A private specialty or qualification name may not equal (case-insensitive) a shared one or another private one in the same clinic. Private rows are visible only to their clinic; shared rows to all.
- A doctor is "in a specialty" only if active with at least one active service. A doctor with no specialty is treated as general physician.
- The booking tool rejects a doctor whose specialty differs from the matched one unless the patient explicitly chose that doctor.
- No clinic treats the matched specialty: Maya says the clinic does not treat that. No substitute is offered.
- Intake answers are chat context only, never stored.
- Emergency keywords are detected on the server; the reply names 112 and does not book.
- Maya never gives medical advice or a diagnosis.
- Talk uses browser speech recognition and synthesis, shown only where supported (Chrome, Edge); the text box always works. "Book without chat" is unchanged.
- Every migration has a tested downgrade. Existing 305 backend tests keep passing. Module protocol (CLAUDE.md): run tests, ruff, mypy, `alembic check`; log in `docs/TESTING.md`; update `docs/DEVELOPMENT_PLAN.md`, `docs/DATABASE_SCHEMA.md`, and `COMMANDS.md` if any command or env var changes.

## Review Focus

1. A patient phrase that matches two specialties ("child with a tooth infection") or none: asks one clarifying question, then the not-treated message; never a confident wrong route (Task 5).
2. An emergency phrase mixed into an ordinary request ("chest pain, I want a skin doctor"): emergency wins, nothing is booked (Task 5).
3. A doctor with the right specialty but no active service, or inactive, is not offered (Task 5).
4. Existing doctors with no specialty remain bookable and behave as general physician; an old clinic is not told "we don't treat that" for a general need (Tasks 5 and 6).
5. Browser without speech support, or microphone permission denied: page still works through the text box and shows no dead button (Task 8).

---

### Task 1: Masters tables, models and read API

**Files:**
- Create: `services/api/alembic/versions/0013_specialty_masters.py`, `services/api/app/models/masters.py`, `services/api/app/repositories/masters.py`, `services/api/app/schemas/masters.py`, `services/api/app/api/v1/endpoints/masters.py`
- Modify: `services/api/app/models/__init__.py`, `services/api/app/api/v1/router.py`
- Test: `services/api/tests/api/test_masters.py`

**Interfaces:**
- Produces tables: `specialties(id, organization_id NULL, name, slug, keywords text[], symptoms text[], wording_notes text, intake_questions jsonb, is_active)`, `specialty_starter_services(id, specialty_id FK, name, description, duration_minutes)`, `qualifications(id, organization_id NULL, name, field NULL)`. Unique on `(coalesce(organization_id, '00000000-0000-0000-0000-000000000000'), lower(name))` for both `specialties` and `qualifications`.
- Produces: `GET /masters/specialties` → shared plus the caller's private, each with starter services; `GET /masters/qualifications`; `GET /masters/roles` → the five clinic roles with display names. All need an authenticated clinic member.
- `MasterRepository.specialties_for(org_id) -> list[Specialty]` and `.qualifications_for(org_id)`: `organization_id IS NULL OR = org_id`.

- [ ] **Step 1: Write failing tests:** after migration the tables exist; `GET /masters/specialties` as clinic A returns shared rows only; a private row inserted for clinic B is absent for A; unauthenticated gets 401; `GET /masters/roles` returns exactly the five existing roles.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Write migration 0013, models, repository, schemas, endpoints.** Downgrade drops the tables.
- [ ] **Step 4: Run the new tests and the full suite;** run `alembic downgrade -1 && alembic upgrade head`.
- [ ] **Step 5: Commit** — `git commit -m "Add specialty, starter service and qualification masters, migration 0013"`

---

### Task 2: Seed data for the ten specialties and qualifications

**Files:**
- Create: `services/api/alembic/versions/0014_seed_specialties.py`, `services/api/app/seed/specialties.py` (plain data module the migration reads)
- Test: `services/api/tests/api/test_masters_seed.py`

**Interfaces:**
- Produces: for each of the ten specialties, 4–6 starter services (name, description, duration), 10+ keywords, 10+ symptoms/needs, `wording_notes` (one paragraph of tone and vocabulary for Maya), and 4–6 `intake_questions` (list of strings). Qualifications include MBBS, BDS, MD, MS, DNB, MDS, DGO, DCH, DM, MCh, BPT, MPT, DOMS, DLO.

- [ ] **Step 1: Write failing tests:** exactly ten shared specialties exist with the expected slugs; each has between 4 and 6 starter services, at least 10 keywords and symptoms, and at least 4 intake questions; no keyword is shared between two specialties' `keywords` lists (symptoms may overlap); the required qualifications exist.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Author the seed data module and the migration** that inserts it idempotently; downgrade deletes only the shared rows it inserted. Content is the builder's, medically conventional, India-appropriate durations; no prices.
- [ ] **Step 4: Run tests and downgrade/upgrade.**
- [ ] **Step 5: Commit** — `git commit -m "Seed ten specialties, starter services and qualifications, migration 0014"`

---

### Task 3: Private custom entries

**Files:**
- Modify: `services/api/app/api/v1/endpoints/masters.py`, `services/api/app/repositories/masters.py`, `services/api/app/schemas/masters.py`, `services/api/app/core/permissions.py` if a new permission is needed
- Test: `services/api/tests/api/test_masters_custom.py`

**Interfaces:**
- Produces: `POST /masters/specialties`, `PATCH`/`DELETE /masters/specialties/{id}` (private rows only), `POST`/`DELETE /masters/qualifications`. A custom specialty takes the same fields as a shared one plus its own starter services. Allowed for owner and clinic admin. Shared rows return 403 on edit or delete.

- [ ] **Step 1: Write failing tests:** owner creates a custom specialty and sees it; clinic B does not; duplicate of a shared name (any case) → 409; duplicate of own private name → 409; receptionist → 403; editing a shared row → 403; deleting a private specialty in use by a doctor → 409.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Implement endpoints and collision checks.**
- [ ] **Step 4: Run tests and the full suite.**
- [ ] **Step 5: Commit** — `git commit -m "Let owners add private specialties and qualifications"`

---

### Task 4: Doctor specialty, qualifications and starter-service copy

**Files:**
- Create: `services/api/alembic/versions/0015_staff_specialty.py`
- Modify: `services/api/app/models/scheduling.py` (Staff gets `specialty_id`; new `StaffQualification`), `services/api/app/schemas/scheduling.py`, `services/api/app/api/v1/endpoints/staff.py`, `services/api/app/repositories/scheduling.py`, `services/api/app/api/v1/endpoints/portal.py` (public doctor list includes specialty and qualifications)
- Test: `services/api/tests/api/test_staff_specialty.py`

**Interfaces:**
- Produces: `staff.specialty_id UUID NULL` FK to `specialties`; `staff_qualifications(staff_id, qualification_id, organization_id)`. Staff create/update accept `specialty_id` and `qualification_ids`; responses include them. `POST /staff/{id}/starter-services` → copies the specialty's starter services as new active `services` rows for the clinic (skipping names the clinic already has), attaches them to that doctor via `staff_services`, returns the created services. The specialty and qualification ids must be shared or the caller's own, else 422.

- [ ] **Step 1: Write failing tests:** set specialty and qualifications on a doctor; another clinic's private specialty id → 422; copy creates the starter services and links them; running copy twice creates no duplicates; editing the master later leaves existing services unchanged; the public doctor list shows specialty and qualifications; doctors without a specialty still list.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Write migration 0015, model changes, endpoints.**
- [ ] **Step 4: Run tests, full suite, downgrade/upgrade.**
- [ ] **Step 5: Commit** — `git commit -m "Add doctor specialty and qualifications and starter service copy, migration 0015"`

---

### Task 5: Maya routing — tools, enforcement, prompt

**Files:**
- Create: `services/api/app/services/specialty_routing.py`
- Modify: `services/api/app/ai/tools/definitions.py`, `services/api/app/ai/prompts/system.py`, the code that builds the directory for the prompt (`services/api/app/services/chat.py` or where `directory` is produced)
- Test: `services/api/tests/unit/test_specialty_routing.py`, `services/api/tests/api/test_chat_specialty.py`

**Interfaces:**
- Produces in `specialty_routing.py`: `is_emergency(text: str) -> bool`; `async def match_specialty(db, org_id, text) -> SpecialtyMatch` where `SpecialtyMatch` has `status: Literal["match","ambiguous","none"]` and `candidates: list[Specialty]`; `async def doctors_for_specialty(db, org_id, specialty_id) -> list[Staff]` (active, at least one active service; includes no-specialty doctors only when the specialty is general physician).
- New tools: `find_specialty(need: str)` → status plus candidate names and ids, or the emergency reply; `list_doctors_for_specialty(specialty_id: UUID)` → doctors with name, qualifications, specialty, next free slot (computed for the doctor's first active service at the patient's branch). When no doctor exists, the result carries `clinic_treats: false`.
- `prepare_booking` gains a server check: if the conversation has a matched specialty and the chosen doctor's specialty differs and the patient did not explicitly choose that doctor, raise `ToolError("specialty_mismatch", …)`.
- Prompt: rule that Maya starts from the patient's need, uses `find_specialty` then `list_doctors_for_specialty`, asks the chosen doctor's intake questions (kept as chat context only), never gives medical advice, says plainly "this clinic does not treat that" when `clinic_treats` is false, and on an emergency result tells the patient to call 112 and books nothing. The directory lists each doctor's specialty, qualifications and the specialty's wording notes.

- [ ] **Step 1: Write failing tests**
  - Unit: a table of sample phrases per specialty (at least 3 each: "skin rash"→dermatologist, "root canal"→dentist, "my child has fever"→pediatrician…) returns `match`; "tooth infection in my child" returns `ambiguous` with both candidates; gibberish returns `none`; `is_emergency("chest pain")` and `is_emergency("can't breathe")` are true, `is_emergency("skin rash")` false.
  - API (scripted LLM): the full flow need → specialty → doctors → booking succeeds; clinic with only dentists asked about skin gets the not-treated message and no booking tool call; "chest pain, I want a skin doctor" returns the 112 reply and creates no appointment; a doctor with the specialty but no active service is not listed; a no-specialty doctor is offered for a general need; `prepare_booking` with a mismatched doctor and no explicit choice fails with `specialty_mismatch`; clinic B's private specialty never routes for clinic A.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Implement routing service, tools, prompt and directory changes.** The match method is the builder's choice (keyword/symptom scoring is the expected baseline); document it in the module docstring.
- [ ] **Step 4: Run the new tests, then the full suite** (existing chat and dental-clinic scenario tests must still pass).
- [ ] **Step 5: Commit** — `git commit -m "Route patient needs to specialty and doctor in Maya"`

---

### Task 6: Dashboard — doctor specialty, qualifications, custom entries, checklist

**Files:**
- Modify: `apps/web/src/components/dashboard/staff/staff-card.tsx`, the staff create/edit form, the setup checklist component, API client types
- Create: a small component for managing custom specialties/qualifications under the staff screen
- Test: `apps/web/e2e/specialty-setup.spec.ts`

**Interfaces:**
- Consumes: `GET /masters/*`, `POST /masters/*`, `POST /staff/{id}/starter-services`, staff `specialty_id`/`qualification_ids`.
- Produces: in staff create/edit, a specialty select and a qualification multi-select (shared plus private); after choosing a specialty an "Add starter services" button showing what will be created; an owner/clinic-admin "Add your own specialty" dialog. The setup checklist gains an item "Set a specialty for each doctor" that clears when every active doctor has one.

- [ ] **Step 1: Write failing Playwright tests:** owner creates a dermatology doctor, picks MD, adds starter services and sees acne/skin services listed; adds a custom specialty and assigns it; a receptionist does not see the custom-entry control; checklist item appears for a doctor with no specialty and disappears after setting one.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Build the UI** following existing staff and checklist styles, light and dark themes.
- [ ] **Step 4: Run `npm run lint`, `tsc`, `npm run e2e`.**
- [ ] **Step 5: Commit** — `git commit -m "Add specialty and qualification setup to the staff screens"`

---

### Task 7: Talk-or-Type patient page

**Files:**
- Modify: `apps/web/src/app/book/[slug]/page.tsx` and the components behind the current Ask Maya panel and booking flow
- Create: `apps/web/src/components/patient/talk-hero.tsx`, `apps/web/src/lib/speech.ts`
- Test: `apps/web/e2e/talk-or-type.spec.ts`

**Interfaces:**
- Produces in `speech.ts`: `function speechSupport(): { recognition: boolean; synthesis: boolean }`; `function startListening(onResult: (text: string) => void, onState: (s: "listening" | "idle" | "denied" | "error") => void): () => void` (returns a stop function); `function speak(text: string): void`.
- Page: a large "Talk to Maya" button (shown only when `speechSupport().recognition`), a text box labelled "or type here", doctors listed small, a small "Book without chat" link. Replies from the existing chat endpoint are shown and, when the turn started by voice, spoken. The Ask Maya side panel is removed from this page; the chat endpoint and sessions are unchanged.

- [ ] **Step 1: Write failing Playwright tests:** page shows the text box and doctor list; typing "I have a skin rash" reaches doctors for the dermatology doctor (scripted/seeded LLM as in `maya.spec.ts`); with a stubbed `SpeechRecognition` the Talk button turns a spoken phrase into a message and the reply is passed to `speechSynthesis.speak`; with speech APIs undefined no Talk button renders; with a stubbed permission-denied error a message appears and the text box still works; "Book without chat" still opens the form flow.
- [ ] **Step 2: Run to verify they fail.**
- [ ] **Step 3: Implement speech helpers and the hero page,** reusing the existing chat client and theme.
- [ ] **Step 4: Run `npm run lint`, `tsc`, `npm run build`, `npm run e2e`;** existing portal and Maya specs must still pass or be updated for the removed side panel.
- [ ] **Step 5: Commit** — `git commit -m "Open the booking link on Talk or Type with Maya"`

---

### Task 8: Seed script for demo specialties, browser check, docs gate

**Files:**
- Modify: `services/api/scripts/seed_test_organization.py` (or add `seed_multispecialty_clinic.py`), `docs/TESTING.md`, `docs/DEVELOPMENT_PLAN.md`, `docs/DATABASE_SCHEMA.md`, `docs/SECURITY.md`, `COMMANDS.md`

- [ ] **Step 1: Add a demo clinic** with a dentist, a dermatologist and a pediatrician (and no cardiologist), each with starter services and hours.
- [ ] **Step 2: Run everything:** full backend suite, ruff, mypy, `alembic check`, downgrade to base and back on a scratch database, web lint/tsc/build/e2e. Record exact counts.
- [ ] **Step 3: Browser check** of the main flows in Chrome with real speech: speak "I have a skin rash" and book; ask for a cardiologist and get the not-treated message; say "chest pain" and get the 112 reply; confirm Talk is absent in a browser without speech support (Firefox). Note findings.
- [ ] **Step 4: Update docs:** TESTING results; DEVELOPMENT_PLAN module rows and change log; DATABASE_SCHEMA tables; SECURITY note (private entries isolation, emergency handling, no medical advice); COMMANDS for the new seed script; list known limits (Chrome/Edge speech only, keyword routing, English only).
- [ ] **Step 5: Commit** — `git commit -m "Log specialty masters and Talk-or-Type results, update plan and docs"`

---

## Self-review notes

- Spec coverage: masters and roles (T1, T2), private entries (T3), per-doctor specialty and starter copy (T4), Maya flow, enforcement, not-treated and emergency (T5), dashboard setup (T6), Talk-or-Type page (T7), tests, docs and browser gate (T8).
- Calls from the spec's "made by me" list each have a task: collision rules (T3), doctor-in-specialty rule and no-specialty treatment (T5), intake not stored (T5, no table), form path unchanged and chat endpoint reused (T7), 112 (T5).
- Task 5 depends on Task 4's staff fields; Task 6 and 7 depend on the API from Tasks 1–5.
