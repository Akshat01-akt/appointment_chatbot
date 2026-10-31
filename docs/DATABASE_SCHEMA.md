# Database Schema

PostgreSQL, SQLAlchemy 2.x, Alembic. **Status: design only, no migrations yet.**

## Global rules
- UUID primary keys; `created_at`/`updated_at` in UTC (`timestamptz`).
- `organization_id` on every org-owned table (also child tables and knowledge chunks) with FK and index.
- Store each organization's and location's IANA timezone (e.g. `Asia/Kolkata`).
- Recurring hours are local business time; convert slots to UTC for storage and conflict checks.
- Foreign keys, unique constraints, and status fields throughout; soft delete only where required, with documented retention.
- Store provider identifiers, never raw card data; secrets encrypted or hashed.
- Tenant isolation enforced in repositories; RLS as extra defense.

## Implemented notes (0002)
- Emails stored lower-case with a unique index. Enum columns are VARCHAR (stored as enum member names).
- Session, email-token and invitation secrets are stored only as SHA-256 hashes.
- `memberships` unique on (user, organization); role is per organization. `users.is_platform_admin` marks platform super admins.
- `locations` is the first tenant-owned table (`organization_id` FK, cascade delete, indexed).

## Implemented notes (0003)
- `appointments` stores `start_at/end_at` (what the customer sees) and `blocked_start/blocked_end` (those plus the service buffers). The exclusion constraint uses `staff_id WITH =` and `tstzrange(blocked_start, blocked_end) WITH &&` for `CONFIRMED` rows only, so cancelled appointments free the time and back-to-back bookings are allowed.
- `UNIQUE (organization_id, idempotency_key)` makes retries safe; `request_fingerprint` detects a reused key with a different body.
- Weekly hours are `time` values in organization-local time (`staff_availability`); gaps between rows on a weekday are breaks. Time off is stored as UTC periods.
- Money is stored as integer minor units (`price_minor`) plus a currency code.
- Concurrency: bookings take transaction-scoped advisory locks (idempotency key first, then staff ids in sorted order) and re-check availability under the lock; cancel/reschedule lock the appointment row (`FOR UPDATE`).

## Implemented notes (0004-0005)
- `knowledge_chunks.embedding` is `vector(256)`; the hashing embedder produces 256 dimensions. A real embedding provider must match this size or the column must be migrated. No ANN index yet (fine for small tenants).
- Every chunk carries `organization_id`; retrieval filters on both the chunk and its document.
- `conversations.token_hash` is the visitor's secret; `conversations.state` (JSONB) holds one pending confirmation (`pending`), cleared after it runs or fails.
- `messages.tool_trace` (JSONB) records what the assistant did on each reply (tool names, arguments, results).
- `appointments.conversation_id` links an AI-made booking to its conversation; customers may only manage appointments with their own conversation id.

## Entities
| Table | Key fields / purpose |
|---|---|
| users | email (unique), password_hash, status, email_verified_at |
| organizations | name, slug (unique), timezone, industry, settings, status |
| memberships | user_id, organization_id, role, permissions; unique (user, org) |
| invitations | organization_id, email, role, token_hash, expires_at, status |
| locations | organization_id, address, timezone, status |
| receptionist_configs | organization_id, name, greeting, language, tone, fallback, version, status (draft/published/paused) |
| knowledge_documents | organization_id, file ref, processing status/error, metadata |
| knowledge_chunks | document_id, organization_id, text, embedding (pgvector) |
| services | organization_id, name, duration, buffer_before/after, price, lead time, policies |
| staff | organization_id, profile, status; staff_services (staff↔service), staff_locations |
| staff_availability | staff_id, weekday, start/end local time, breaks |
| availability_exceptions | staff_id, date/range, unavailable or override |
| customers | organization_id, contact details, consent flags/timestamps |
| appointments | organization_id, customer_id, staff_id, service_id, location_id, start_at, end_at, status, idempotency_key |
| appointment_status_history | appointment_id, from/to status, actor, reason, at |
| conversations | organization_id, channel, customer_id, status (ai/human/resolved) |
| messages | conversation_id, organization_id, sender, content, delivery status |
| integrations | organization_id, provider, encrypted credentials ref, status |
| api_keys | organization_id, prefix, key_hash, scopes, revoked_at, last_used_at |
| webhook_endpoints | organization_id, url, events, signing secret ref |
| webhook_deliveries | endpoint_id, event, attempts, status, response metadata |
| subscriptions | organization_id, plan, provider ref, status, period |
| entitlements | organization_id, feature, limit |
| usage_records | organization_id, metric, quantity, period |
| audit_logs | organization_id (nullable for platform), actor, action, resource, at |

## Implemented notes (0013-0015)
- Shared rows have `organization_id IS NULL` and are read-only through the API; a clinic's private specialties and qualifications carry its id and are never returned to other clinics. A clinic cannot reuse a shared name.
- A doctor's specialty is optional. A starter service is a template: "copy" creates ordinary clinic `services` by content (an existing service with the same name is attached instead), so later edits to the specialty never change the copies.
- A specialty or qualification that a doctor uses cannot be deleted (409). No intake answers are stored anywhere (no table).

## Booking integrity
- Exclusion constraint (needs `btree_gist`): no two active appointments for the same `staff_id` with overlapping `tstzrange(start_at, end_at)`.
- Unique `(organization_id, idempotency_key)` for create requests.
- Booking occurs in a transaction that re-validates availability at commit.
- Buffers: decide whether they extend the blocked range (recommended: include in the range).

## Extensions
`pgcrypto`/`uuid-ossp` (or app-generated UUIDs), `btree_gist`, `vector`.

## Retention & deletion (to define)
Customer data export and deletion, conversation retention period, audit log retention, voice recording handling.

## Migration log
| Revision | Description | Date |
|---|---|---|
| 0001 | Enable `btree_gist` and `vector` extensions (no tables) | 2026-10-24 |
| 0015 | `staff.specialty_id` (nullable FK to `specialties`, `ON DELETE RESTRICT`, indexed); `staff_qualifications` (staff_id, qualification_id, organization_id; a doctor's qualifications) | 2026-10-31 |
| 0014 | Data only: seeds the shared (organization_id NULL) specialties, their starter services and the shared qualifications from the frozen snapshot `app/seed/specialties_v1.py` | 2026-10-31 |
| 0013 | `qualifications` (organization_id NULL = shared, name, field), `specialties` (organization_id NULL = shared, name, slug, keywords, symptoms, wording_notes, intake_questions, is_active), `specialty_starter_services` (specialty_id, name, description, duration_minutes). Names are unique per clinic and among shared rows, case-insensitively | 2026-10-31 |
| 0012 | `organization_mail_settings` (one row per clinic: provider, SMTP server, login, encrypted password, from address, last test status) | 2026-10-30 |
| 0011 | `appointment_reminders` (one claimed row per appointment, kind, recipient and start time; unique) | 2026-10-30 |
| 0005 | `receptionist_configs`, `conversations`, `messages`; `appointments.conversation_id` | 2026-10-24 |
| 0004 | `knowledge_documents`, `knowledge_chunks` (pgvector `vector(256)`) | 2026-10-24 |
| 0003 | `services`, `staff`, `staff_services`, `staff_availability`, `availability_exceptions`, `customers`, `appointments` (exclusion constraint `ex_appointments_no_overlap`), `appointment_status_history` | 2026-10-24 |
| 0002 | `users`, `sessions`, `email_tokens`, `organizations`, `memberships`, `invitations`, `locations` | 2026-10-24 |
