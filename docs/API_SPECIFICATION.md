# API Specification

**Status: proposed route catalogue; refine payloads during implementation.** The FastAPI OpenAPI schema becomes the source of truth once endpoints exist.

## Conventions
- Base path `/api/v1`. Public customer endpoints (`/public/{slug}/…`) are separate from authenticated admin endpoints.
- JSON; UUID ids; timestamps ISO-8601 UTC.
- Auth: dashboard via httpOnly session cookie (`session`); unsafe requests with a foreign `Origin` are rejected (403 `csrf_blocked`); server integrations via org-scoped API key; public via widget slug only (no privileges).
- Tenant derived from the authenticated principal, never trusted from request bodies or IDs alone.
- Pagination: `?limit=&cursor=`; filtering via query params.
- Idempotency: `Idempotency-Key` header on appointment create/reschedule/cancel.
- Error format (stable):
  ```json
  {"error": {"code": "slot_unavailable", "message": "…", "details": {}, "request_id": "…"}}
  ```
- Status codes: 400/422 validation, 401, 403, 404 (also for cross-tenant), 409 conflict, 429 rate limit.

## Endpoints
| Module | Endpoints |
|---|---|
| Ops | `GET /health`, `GET /ready` |
| Auth ✅ | `POST /auth/register`, `/auth/login`, `/auth/logout`, `/auth/verify-email`, `/auth/resend-verification`, `/auth/forgot-password`, `/auth/reset-password`; `GET /auth/me` (no refresh: sessions slide) |
| Organizations ✅ | `GET/PATCH /organizations/me` (organization chosen from the caller's memberships; send `X-Organization-ID` when in several) |
| Clinic mail account ✅ | `GET/PUT/DELETE /organizations/me/mail`, `POST /organizations/me/mail/test` (owner and clinic admin only; the password is write-only, never returned; the test mails the signed-in user through the clinic account with no fallback) |
| Team ✅ | `GET /organizations/me/members`, `POST /organizations/me/invitations`, `POST /invitations/accept` |
| Locations ✅ | `GET/POST /locations`, `GET/PATCH/DELETE /locations/{id}` (cross-tenant ids return 404) |
| Receptionist ✅ | `GET/PUT /receptionist`, `POST /receptionist/publish`, `POST /receptionist/pause`, `POST /receptionist/preview` (staff test chat) |
| Knowledge ✅ | `GET/POST /knowledge/documents` (FAQ or text), `POST /knowledge/documents/upload` (.txt/.md ≤200 KB), `GET/PATCH/DELETE /knowledge/documents/{id}`, `POST …/{id}/reindex`, `POST /knowledge/search` |
| Services ✅ | `GET/POST /services`, `GET/PATCH/DELETE /services/{id}` (delete returns 409 `service_in_use` if it has appointments; deactivate instead) |
| Staff ✅ | `GET/POST /staff`, `GET/PATCH/DELETE /staff/{id}`, `GET/PUT /staff/{id}/availability` (weekly hours), `GET/POST /staff/{id}/exceptions`, `DELETE /staff/{id}/exceptions/{exception_id}` (time off) |
| Appointments ✅ (staff-side) | `GET /availability?service_id&date[&staff_id]`, `POST /appointments` (`Idempotency-Key` header; omit `staff_id` to auto-assign), `GET /appointments?from&to&staff_id&status`, `GET /appointments/{id}`, `POST /appointments/{id}/reschedule`, `POST /appointments/{id}/cancel` |
| Customers ✅ (list only) | `GET /customers` |
| Conversations ✅ | `GET /conversations?status_filter=`, `GET /conversations/{id}`, `POST /conversations/{id}/messages` (staff reply, takes over), `POST …/resolve`, `POST …/return-to-assistant` |
| Public (partly ✅) | ✅ `GET /public/{slug}/widget-config`, ✅ `POST /public/{slug}/chat` (no token starts a conversation and returns one), ✅ `GET /public/{slug}/chat/history` (`X-Conversation-Token`); planned: availability and appointment endpoints |
| Integrations | `GET/POST /integrations`, `POST /webhooks/inbound/{provider}` |
| API keys | `GET/POST /api-keys`, `POST /api-keys/{id}/rotate`, `DELETE /api-keys/{id}` |
| Webhooks | `POST /webhook-endpoints`, `GET /webhook-deliveries` |
| Analytics | `GET /analytics/overview`, `GET /analytics/usage` |
| Billing | `GET /billing/subscription`, `POST /billing/checkout`, `POST /webhooks/billing` |
| Platform admin | `/platform/organizations`, `/platform/usage`, `/platform/audit-logs` |

## Rules
- Public appointment management requires a secure token or authenticated account proving ownership.
- Public endpoints have their own rate limits and abuse protection.
- Outgoing webhooks are signed (HMAC) with timestamp; inbound webhooks verify signatures.
- Entitlements checked server-side per request.

## Implemented behaviour (Phase 2)
- Errors use `{"error": {"code", "message", "details?"}}`; validation errors are 422 with per-field `details`. `request_id` is returned in the `X-Request-ID` header.
- Auth endpoints are rate limited per IP (default 10/min, 429).
- Roles: `owner`, `admin`, `receptionist_manager`, `staff`. Permissions: see `app/core/permissions.py`. Only owners can invite owners; inviting requires a verified email.
- `forgot-password` always returns 202; reset revokes all of the user's sessions.
- Not yet: audit logs, role changes/removal, refresh endpoint (not needed).

## Implemented behaviour (Phase 3)
- Times are ISO-8601 with a timezone; naive timestamps are rejected (422). Availability `date` is the local date in the organization's timezone. Slots sit on a 15-minute grid.
- Booking errors: `slot_unavailable` (409, also returned when a concurrent booking wins), `staff_not_eligible` / `service_inactive` (422), `invalid_state` (409), `idempotency_conflict` (409), `policy_window` (403, customer-facing rules only).
- A repeated `Idempotency-Key` with the same body returns the original appointment; with a different body, 409.
- Dashboard (staff) bookings ignore lead time; the customer-actor rules (lead time, horizon, change window) are implemented in `AppointmentService` and tested, but no public endpoint uses them yet.
- Roles: owner/admin manage services and staff; receptionist managers book/reschedule/cancel; staff are read-only.

## Implemented behaviour (Phase 5)
- Public chat works only while the receptionist is **published**; otherwise it returns 404. Rate limit 30/min per IP (429). Messages are capped at 1000 characters.
- The conversation token is the visitor's secret (stored hashed). One message at a time per conversation: a second one during a reply gets 409 `conversation_busy`.
- When a conversation is handed to a person, the assistant stays silent; customer messages are stored and the reply is a fixed holding message.
- CORS for the embeddable widget on other origins is **not** configured yet (Phase 6).

## Changelog
| Date | Change |
|---|---|
| 2026-10-24 | Initial proposal. |
| 2026-10-24 | Phase 5 endpoints implemented (knowledge, receptionist, conversations, public chat). |
| 2026-10-24 | Phase 3 endpoints implemented (services, staff, availability, appointments, customers list). |
| 2026-10-24 | Phase 2 endpoints implemented (auth, organizations, team, locations). |
