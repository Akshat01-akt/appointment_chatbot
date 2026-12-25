#!/usr/bin/env sh
# Build and (re)start the stack on the server. Run from anywhere; safe to repeat for updates.
set -eu
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "Missing .env: copy deploy/.env.production.example to .env and fill it in."; exit 1; }
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps
echo "Migrations run automatically when the api container starts."
