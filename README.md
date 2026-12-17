# Campus foundation — Phase 3 discovery

Start at `/` for public discovery, `/saved` for saved events and `/preferences` for interests and follows. Production discovery remains closed. [Current acceptance status](docs/acceptance-report.md) and [the discovery laboratory](docs/phase-3-engineering-walkthrough.md) describe verified checks and outstanding live tests.

Use `./scripts/test-acceptance.sh` for isolated verification. Use `./scripts/phase3-preview.sh` for an independent fictional preview on a Docker-enabled host. Both use dedicated projects. Do not target the development database or the existing authentication demonstration.

## Existing event management

Open **Event configuration** from a preview or institutional review to work with sub-events, schedules, participation policies, media, assignments and invitations. A delegated member can open their assignment from /organizer. Revisions 0004–0006 build on the 231-case Phase 2B baseline. PostgreSQL needs btree_gist. Development uploads live in the private media_data volume. Read the [storage recovery exercise](docs/testing-lab.md) before maintenance.

The event workflow now connects the organizer dashboard at `/organizer`, the institutional review queue at `/institution/events/approvals` and public listings at `/events`. Revision 0003 adds approval history. Use separate verified organizer and institution administrator accounts in the same approved institution. Public discovery remains disabled in production pending safeguarding review.

[Current acceptance report](docs/acceptance-report.md) · [Engineering walkthrough](docs/phase-2-engineering-walkthrough.md) · [ERD](docs/erd.md) · [API reference](docs/api-design.md)

The Phase 2A baseline comprised 185 cases including all 149 Phase 1 cases. The original `test.py` is preserved. Live Google OAuth, production HTTPS, guardian consent, child safety and operational readiness remain separate launch gates.

## Start

Copy `.env.example` to `.env` and replace the database password (also in DATABASE_URL) and JWT secret. Never commit `.env`.

```sh
cp .env.example .env
docker compose up --build
```

The automatic `compose.override.yaml` starts Mailpit for local email delivery with the default command. The explicit development override also provides Mailpit and enables hot reload:

```sh
docker compose -f compose.yaml -f compose.dev.yaml up --build
docker compose exec backend python -m scripts.seed
docker compose exec backend python -m scripts.bootstrap_admin
```

The bootstrap is interactive and development-only. Seed users have random unknown passwords; use the forgot-password workflow and Mailpit to set one. Roles and permissions are installed by migration, including without development seeds. Institutions submitted through the UI remain pending until platform review; approval grants the submitter an institution administrator membership.

Frontend: http://localhost:3000; API: http://localhost:8000; Swagger: http://localhost:8000/docs; development inbox: http://localhost:8025. PostgreSQL is accessible only within Compose at `postgres:5432`. Named volume `postgres_data` persists through container restarts and `docker compose down`; `down -v` destroys it.

## Local tools and tests

```sh
cd backend
uv sync
# Set DATABASE_URL and JWT_SECRET for CLI/API commands.
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --no-access-log
# Create a separate PostgreSQL database campus_test; never point tests at campus.
TEST_DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST:5432/campus_test uv run pytest -q
cd ../frontend
npm install
npm run lint
npm run typecheck
npm test
npm run build
# From repository root, run the real isolated API/PostgreSQL/Mailpit browser stack:
cd ..
./scripts/test-acceptance.sh
```

Production requires unique credentials, HTTPS, production APP_ENV and working SMTP with STARTTLS. Do not deploy this foundation before completing [security gates](docs/security.md). Google OAuth is disabled without credentials and has not been live-tested. Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REDIRECT_URI, register that exact callback with Google, and restart the backend to enable it. Existing local accounts are not automatically linked.

See [architecture](docs/architecture.md), [schema](docs/database-design.md), [ERD](docs/erd.md), [API](docs/api-design.md) and [authentication](docs/authentication.md).

## SMTP host resolution

Inside Compose, use `SMTP_HOST=mailpit` and `SMTP_PORT=1025`. When running FastAPI directly on your computer, use `SMTP_HOST=127.0.0.1` and `SMTP_PORT=1025`; Docker service hostnames only resolve inside Docker. Mailpit publishes SMTP on loopback only and its inbox is http://localhost:8025.

After changing SMTP settings, recreate/restart the backend. For local Docker startup, run `docker compose up -d --build`. For production, explicitly use `docker compose -f compose.yaml up -d --build` with a real SMTP host; this excludes the automatic local override.
