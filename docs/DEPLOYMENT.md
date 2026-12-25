# Deploying (test/staging server and AWS)

One recipe for both: a Linux server runs `docker-compose.prod.yml` (db, redis, api, worker, web, caddy).
Only Caddy is reachable from the internet; it gets the HTTPS certificate itself. The API runs the
database migrations every time it starts.

## What you need
- Ubuntu 22.04/24.04 server, 2 CPU / 4 GB RAM or more, SSH access.
- A (sub)domain whose DNS A record points at the server's public IP.
- Ports 80 and 443 open to the internet (22 only for you). Nothing else.
- An AI key (`ANTHROPIC_API_KEY` or `OPENAI_API_KEY`) and an SMTP login for email.
- The code in a git repository the server can clone (commit and push first).

## Steps (test server)
1. Install Docker: `curl -fsSL https://get.docker.com | sh`, then `sudo usermod -aG docker $USER` and log in again.
2. `git clone <repo> && cd <repo>`
3. `cp deploy/.env.production.example .env` and fill it in (generate NEW `POSTGRES_PASSWORD` and `SECRETS_ENCRYPTION_KEY`; the file explains each).
4. `./deploy/deploy.sh` (builds the images and starts everything; first build takes a few minutes).
5. Open `https://<your domain>`: register the owner, publish Maya, book as a patient.
6. Check: `docker compose -f docker-compose.prod.yml ps` (all Up/healthy) and `docker compose -f docker-compose.prod.yml logs -f api`.

Update later: `git pull && ./deploy/deploy.sh`.

## Steps (AWS)
1. EC2 → launch instance: Ubuntu 24.04, `t3.medium`, 30 GB disk, create a key pair.
2. Security group: inbound 22 (your IP only), 80, 443 (anywhere).
3. Allocate an Elastic IP and attach it (so the address survives restarts). Point the domain at it (Route 53 or your DNS).
4. SSH in and follow the test-server steps above.
5. Backups (do not skip): nightly
   `docker compose -f docker-compose.prod.yml exec -T db pg_dump -U receptionist ai_receptionist | gzip > backup.sql.gz`
   copied to S3, plus EBS snapshots.
6. Later, for scale: RDS PostgreSQL (with the `pgvector` extension) instead of the `db` container, ElastiCache instead of `redis`, ECS Fargate instead of compose. Change `DATABASE_URL`/`REDIS_URL` in `docker-compose.prod.yml` accordingly.

## Things to know
- Use `ENVIRONMENT=production` on staging too: it turns on secure cookies and hides the API docs.
- Voice calls: the phone provider calls `https://<domain>/api/v1/voice/...`; set `VOICE_WEBHOOK_SECRET` first.
- Mobile app: build it with the server's `https://` address.
- Browser tests (`npm run e2e`) are meant for the dev stack, not a deployed server.
- Speech services (`tts`, `stt`) are not in the production file; the voice settings default to the fake engines.
- Rate limits count visitors by their real address (Caddy passes it on; the API trusts it because only Caddy and the web container can reach it).
- Known remaining npm audit finding: `@grpc/grpc-js` through the `firebase` package (the fix is a major Firebase upgrade); the website only uses Firebase Messaging in the browser, not the vulnerable server code.
