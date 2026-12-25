# Free demo deployment (portfolio use)

Website on Vercel, API on Render, Postgres on Neon, Redis on Upstash, DNS on Cloudflare.
**Not yet deployed or verified on these services.** Free-tier limits change; check them at sign-up.

## What a free demo does not have
- No email: Render's free services block SMTP ports, so `EMAIL_BACKEND=memory` (nothing is sent). Patient
  sign-in codes, email verification, password reset and booking emails do not work.
- No reminder worker.
- The API sleeps after 15 idle minutes, so the next visit takes about a minute.
- Vercel's Hobby plan is for personal, non-commercial use only.
- All visitors share one rate limit, because the API sees the website's address.

## 1. Neon (database)
Create a project, preferably in the same region as Render. Copy the **direct** connection string
(not the pooled one) and change its query string to `?ssl=require`:

    postgresql://USER:PASSWORD@HOST/DBNAME?ssl=require

Migrations create the `vector` and `btree_gist` extensions.

## 2. Upstash (Redis)
Create a database and copy the `rediss://` URL.

## 3. Render: API
New > Web Service, connect the GitHub repo, choose the branch. Settings:
- Root directory: `services/api`, runtime: Docker (uses the Dockerfile), instance type: **Free**
- Docker command (free services have no pre-deploy step, so migrate at start):

      sh -c "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"

- Health check path: `/health`

Variables:

    ENVIRONMENT=production
    PORT=8000
    DATABASE_URL=<Neon URL>
    REDIS_URL=<Upstash URL>
    WEB_BASE_URL=https://<your domain>
    CORS_ORIGINS=["https://<your domain>"]
    SECRETS_ENCRYPTION_KEY=<new Fernet key>
    EMAIL_BACKEND=memory

Make the key with
`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.

Then add one AI option:

    # A. Free provider with an OpenAI-compatible API (for example Groq). Untested with this app;
    #    a small free token-per-minute limit may be too low for a booking conversation.
    LLM_PROVIDER=openai
    OPENAI_BASE_URL=https://api.groq.com/openai/v1
    OPENAI_API_KEY=<free key>
    OPENAI_MODEL=<a model that supports tool calling>

    # B. Claude (paid, tested locally). Set a spending limit in the Anthropic console.
    LLM_PROVIDER=anthropic
    ANTHROPIC_API_KEY=<key>
    LLM_MODEL=claude-haiku-5-5
    LLM_REFUSAL_FALLBACK=false

    # C. Free, no key: answers from the knowledge base only and cannot book.
    LLM_PROVIDER=mock

## 4. Vercel: website
Add New > Project, import the same repo. Settings:
- Root directory: `apps/web` (framework detected as Next.js)
- Environment variable `API_URL=https://<your service>.onrender.com` (read at **build** time:
  redeploy after changing)
- Settings > Environments: set the production branch to the branch you pushed
- Settings > Domains: add your domain

## 5. Cloudflare
Add the DNS record Vercel shows, with the proxy switched off ("DNS only").
`WEB_BASE_URL` must match the address visitors use exactly, or sign-in is refused.

## 6. First use
Register on the live site with a **new password**, not one used locally, then add doctors and
publish the receptionist. Some actions need a verified email; with no mail, run in Neon's SQL editor:

    update users set email_verified_at = now() where email = '<your email>';

## Before making the link public
- Do not run the seed scripts against it unchanged: their password is in the repository.
- Use new API keys. Never commit `.env`.
