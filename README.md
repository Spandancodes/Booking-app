# Campus foundation — Phase 2A

An initial implementation of user authentication, private profiles, institutions and scoped memberships. Existing `test.py` is preserved. No event, ticketing or payment modules are included.

**Phase 2A backend foundation passed isolated acceptance.** The 185 distinct tests include all Phase 1 cases and 36 new backend cases. Revision 0002 implements event drafts, categories and venues. Approval, publication and event UI remain future work. See the [engineering walkthrough](docs/phase-2-engineering-walkthrough.md) and [ERD](docs/erd.md).

**Phase 1.2 isolated acceptance passed on December 15, 2026.** All 149 distinct tests and 27 runner stages passed. Live Google OAuth and production child-safety checks remain outstanding. See [current acceptance report](docs/acceptance-report.md), [test strategy](docs/test-strategy.md), [test catalog](docs/test-cases.md) and [practical laboratory](docs/testing-lab.md).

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
