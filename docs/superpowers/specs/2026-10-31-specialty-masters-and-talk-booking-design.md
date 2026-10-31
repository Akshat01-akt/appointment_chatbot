# Specialty masters and Talk-or-Type booking — design

Date: 2026-10-31. Status: draft for approval. Branch: `clinic-roles-access`.

## Intent and why

Today a clinic is one flat list of services and doctors, and the receptionist (Maya) is a side panel on the patient booking page. The product goal is the opposite: any kind of doctor can register, set up in minutes, and Maya is the main way patients book.

Two parts, built in this order:

1. **Masters and specialty-aware Maya.** Reference data for specialties, qualifications and roles; per-doctor specialty; starter services copied from the specialty; Maya routes a patient's need to a specialty, then to that clinic's doctors, then to a time.
2. **Talk-or-Type patient page.** The booking link opens on a big "Talk to Maya" button with a text box under it. Talk works from day one using browser speech recognition and spoken replies.

## Goals

- A clinic owner can register, add doctors with a specialty and qualifications, and get sensible starter services without typing them.
- Services, Maya's wording and the questions she asks differ by specialty (all three, per the user).
- A patient says what they need ("I have a skin rash"); Maya maps it to a specialty, shows only that clinic's doctors in that specialty with qualifications and next free slot, then continues through questions, date and time, and books.
- If the clinic has no doctor in the matched specialty, Maya says so plainly: the clinic does not treat that. She does not offer a substitute.
- The booking link opens on Talk or Type. Talk works in Chrome and Edge from day one.

## Non-goals

- Salons or other non-medical organization types (later).
- A platform-admin screen for editing the shared masters. Shared masters ship as seed data in a migration; only clinic owners add private custom entries.
- The phone voice agent (separate later phase; it will reuse the same booking tools).
- Medical advice, diagnosis, or triage by Maya.
- Row-level security and audit logs (deferred separately).
- Non-English speech recognition tuning.

## Anti-goals (failure even if tests pass)

- Maya routes a patient to the wrong specialty confidently, or invents a doctor, qualification or service the clinic does not have.
- Maya gives medical advice or names a diagnosis.
- Editing a shared master later silently changes any clinic's existing services.
- A clinic's private custom specialty, qualification or service appears for another clinic.
- The Talk button shows on a browser that cannot do speech and does nothing, or the page is unusable without a microphone.
- Maya books a patient with a doctor whose specialty does not match what the patient asked for without the patient choosing that doctor.

## Constraints

- Existing stack and rules: FastAPI, Postgres, SQLAlchemy async, Alembic, Next.js 16; migrations with tested downgrades; CLAUDE.md module protocol (tests run and logged in `docs/TESTING.md`, plan status, `COMMANDS.md` for any new command or env var).
- Existing tenant model (organizations, memberships, branches, five clinic roles) and tenant isolation tests must keep passing. Shared masters are readable by every clinic; private rows carry `organization_id` and are scoped to it.
- The next migration number is 0013 (the earlier restricted-role work is stashed, not merged).
- The existing booking tools and availability engine are reused; Maya's flow changes, not the booking rules.
- Browser speech uses the Web Speech API (recognition and synthesis); no paid speech service in this phase.

## Decided design

### Masters

- **Specialties** (shared seed): general physician, dentist, dermatologist, pediatrician, gynecologist, orthopedist, ENT, eye doctor, cardiologist, physiotherapist. Each has: name, a slug, search keywords and common symptoms or needs (used for routing), Maya wording notes, and a list of intake questions.
- **Starter services** per specialty: 4–6 each, with name and typical duration.
- **Qualifications** (shared seed): MBBS, BDS, MD, MS, DNB and similar, each with a name and optional field.
- **Roles:** the five existing clinic roles are exposed as reference data; behaviour is unchanged.
- **Private custom entries:** an owner can add a custom specialty or qualification for their clinic only. A custom specialty has the same fields as a shared one.

### Doctor and clinic setup

- Each doctor (staff row) has one specialty and any number of qualifications.
- Choosing a specialty for a doctor offers to **copy** its starter services onto that doctor/clinic. Copies are ordinary editable services. Later changes to the master do not alter existing copies.

### Maya

- Tools gain: map a need to a specialty (using the keywords and symptoms in the masters, including the clinic's custom specialties), list this clinic's doctors for a specialty with qualifications and next free slot.
- Flow: need, then specialty, then doctors, then the doctor's intake questions, then date and time, then booking. Maya's prompt includes the chosen doctor's specialty wording and questions plus the clinic's FAQs.
- If no match: ask one clarifying question; if still no match or no doctor in that specialty, say the clinic does not treat that.
- She never diagnoses. For an apparent emergency she tells the patient to contact emergency services (my call; see below).

### Patient page

- `/book/<slug>` opens on a large "Talk to Maya" button with a text box ("or type here") below it and the doctors listed small.
- Talk: tap, speak, the transcript goes to Maya as a normal message, her reply is shown and spoken. Chrome and Edge only; elsewhere only the text box shows.
- A small "Book without chat" link keeps the form path.

## Left to the builder

- Table and column design for masters, private entries and the link from staff to specialty and qualifications.
- How the need-to-specialty mapping is computed (keyword scoring, embeddings on the existing retrieval, or a model call), as long as the anti-goals hold and it is tested with sample patient phrases.
- Exact seed contents (service names, durations, keywords, questions) for the ten specialties.
- Dashboard screens for specialty and qualification selection in staff setup, and for the owner's custom entries.
- Component structure, voice states (listening, thinking, speaking, error) and visual design of the patient page, following the existing portal styles.

## Calls made by me (not the user), for review

- Owners can add private custom specialties and qualifications; only the shared list is curated by the platform.
- Starter services are copied, not linked.
- Emergency wording: Maya points to emergency services and does not try to book.
- No substitute offered when the clinic lacks a specialty (this one is the user's).
- Ten specialties and the Chrome/Edge-only Talk button.
- One specialty per doctor.
- Routing is enforced by the server, not the prompt: the booking tool rejects a doctor whose specialty differs from the matched one unless the patient explicitly chose that doctor.
- A doctor counts as "in a specialty" only if they are active and have at least one active service.
- Existing doctors with no specialty stay bookable. Maya treats them as general physician until the owner sets a specialty; the setup checklist prompts for it. No automatic backfill.
- Intake-question answers are used only as chat context. They are not stored on the appointment or patient record (avoids new health-data storage). The transcript already exists.
- "Next free slot" for a doctor is computed for their first active service at the patient's branch.
- "Book without chat" stays untouched. The new page replaces the Ask Maya side panel but reuses the same chat endpoint and sessions.
- A private specialty or qualification name may not collide with a shared one or another private one in the same clinic. Private entries cannot shadow shared keywords, may have their own starter services, and shared entries cannot be edited or hidden per clinic.
- Emergency detection is keyword-based on the server and the reply names 112, India's national emergency number.

## Done means

- Tests: master seed present after migration; clinic isolation for private entries; copy-not-link behaviour; need-to-specialty mapping on a table of sample phrases per specialty including ambiguous and unmatched phrases; Maya conversation tests for the full flow, the "clinic does not treat that" case, and no medical advice; ruff, mypy, `alembic check`, downgrade tested; the full existing suite still passes.
- Browser/Playwright tests: owner sets up a dermatology doctor and sees starter services; patient types "skin rash" and reaches booking; Talk button hidden in an unsupported browser; speech flow checked manually in Chrome.
- Results logged in `docs/TESTING.md`; `docs/DEVELOPMENT_PLAN.md`, `docs/DATABASE_SCHEMA.md` and `COMMANDS.md` updated.
