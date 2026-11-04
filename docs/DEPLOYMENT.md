# Deployment

**Status: local Docker Compose works for db, redis, api, worker, mailpit (`web` not yet created). Nothing deployed to staging/production.**

## Local development (target)
Docker Compose services: `api` (FastAPI), `web` (Next.js), `db` (PostgreSQL + pgvector), `redis`, `worker`, optional mail catcher.
- Provide `.env.example` for `apps/web` and `services/api` with placeholders only.
- Host ports are offset to avoid clashing with other local projects: Postgres 5434, Redis 6381, API 8000, Mailpit 8025/1025 (override in root `.env`).
- Commands (from repo root unless noted):
  ```
  cp .env.example .env                       # then change the password
  docker compose up -d --build               # db, redis, api, worker, mailpit
  curl localhost:8000/health ; curl localhost:8000/ready
  # backend dev (from services/api)
  python3.13 -m venv .venv && .venv/bin/pip install -e ".[dev]"
  export DATABASE_URL=postgresql://receptionist:change-me@localhost:5434/ai_receptionist_test \
         REDIS_URL=redis://localhost:6381/0 ENVIRONMENT=test
  .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy && .venv/bin/pytest
  .venv/bin/alembic upgrade head            # against DATABASE_URL
  ```
- Web app (from `apps/web`): `npm install`, `npm run dev` (port 3000), `npm run build`. Not yet in Docker Compose. Set `API_URL` (server-side, default `http://localhost:8000`); the browser only talks to the web origin and `/api/v1/*` is proxied to the API. The API must treat the web origin as allowed (`WEB_BASE_URL` / `CORS_ORIGINS`), so run the web app on the port in `WEB_BASE_URL` (3000).
- API env vars added in Phase 2: `WEB_BASE_URL`, `EMAIL_BACKEND` (`smtp`|`memory`), `EMAIL_FROM`, `SMTP_HOST`, `SMTP_PORT`, `SESSION_COOKIE_NAME`, `SESSION_TTL_DAYS`, `AUTH_RATE_LIMIT_PER_MINUTE` (see `services/api/.env.example`). Tests use Redis db 15.
- Verification emails land in Mailpit at http://localhost:8025 locally. Production needs a real SMTP/provider adapter with TLS (the SMTP adapter is plain, no auth).
- AI env vars: `LLM_PROVIDER` (`mock` = knowledge-only answers, no key; `anthropic`), `ANTHROPIC_API_KEY`, `LLM_MODEL` (default `claude-opus-5-5`), `LLM_EFFORT`, `LLM_MAX_TOKENS`, `LLM_REFUSAL_FALLBACK`, `CHAT_MAX_TOOL_ROUNDS`, `CHAT_MAX_MESSAGE_CHARS`, `CHAT_RATE_LIMIT_PER_MINUTE`. Account codes: `EMAIL_CODE_TTL_MINUTES` (default 15) and `EMAIL_CODE_MAX_ATTEMPTS` (default 5) for the verification and password-reset codes. Without a key the receptionist can only quote the knowledge base; it cannot book. Per-conversation locks use Redis.
- Security-related env vars: `LOGIN_MAX_FAILURES` (5) and `LOGIN_LOCK_SECONDS` (900) per account, `MAX_JSON_BODY_BYTES` (500000), `MAX_UPLOAD_BODY_BYTES` (300000), `CHAT_MAX_APPOINTMENTS_PER_CONVERSATION` (3). In production set `ENVIRONMENT=production` (Secure cookies, API docs off), terminate TLS in front, send HSTS from the proxy, and configure trusted proxy headers so rate limits see real client addresses.
- Voice: `VOICE_WEBHOOK_SECRET` (shared secret that signs call webhooks; empty refuses every call), `VOICE_MAX_TURNS` (30), `VOICE_MAX_CONCURRENT_CALLS` (5 per clinic), `VOICE_MAX_CALLS_PER_CALLER_HOUR` (10). The webhook is `POST /api/v1/voice/webhook`; only the mock adapter exists.
- Exotel: in the Voicebot applet set the stream URL to `wss://<EXOTEL_STREAM_KEY>:<EXOTEL_STREAM_TOKEN>@<your host>/api/v1/voice/exotel/stream?sample-rate=8000` (Exotel sends the key and token as Basic auth; both env vars must be set or every stream is refused). The called number must match a phone line added in Dashboard > Calls. `VOICE_MAX_CALL_SECONDS` (1800) ends a stream that runs too long. `VOICE_STT=faster_whisper` turns on listening (install with `pip install ".[speech]"`; the model downloads on first use; `WHISPER_MODEL` base by default, `WHISPER_DEVICE` cpu|cuda|auto, `WHISPER_COMPUTE_TYPE` int8). `VOICE_TTS` only accepts `fake` until Indic-TTS is added. The API Docker image does not include the `speech` extra yet.
- Seed script for synthetic data: not yet written.
- Migrations are not yet run automatically by the `api` container; run `alembic upgrade head` explicitly.
- Never commit `.env`, secrets, keys, or real customer data.

## Environments
| Env | Purpose |
|---|---|
| local | Docker Compose, mock providers |
| staging | Production-like, test provider accounts |
| production | Managed hosting, live providers |

## Configuration
Validated at startup (fail fast). Secrets from a secret manager or platform env, not images. Provider choice via config.

## CI/CD (target)
On every PR: install, lint, type-check, migration check, tests, build, dependency/container scan. On main: build images, deploy to staging; manual promotion to production.

## Database
- Alembic migrations run as a release step before new app version.
- Backward-compatible migrations (expand → migrate → contract) to enable rollback.
- Automated backups with tested restore procedure; record RPO/RTO targets.

## Operations
- Health: `/health` (liveness), `/ready` (DB/Redis).
- Monitoring: structured logs, metrics, error tracking, alerts on queue depth, failed deliveries, error rate.
- Workers scaled independently of the API.

## Rollback
Redeploy previous image; avoid destructive migrations without a down path or backup. Document per release.

## Checklists (fill in later)
- [ ] Domain, TLS, CORS origins, cookie settings
- [ ] Object storage bucket + access policy
- [ ] Email/SMS sender verification
- [ ] Billing webhooks configured
- [ ] Backup + restore drill completed
- [ ] Load test completed
