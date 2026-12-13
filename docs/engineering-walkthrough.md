# Engineering walkthrough

This document describes the code in this repository after Phase 1.1 hardening. It explains implemented behavior, not a claim that the unexecuted PostgreSQL/browser acceptance suite has passed. See [acceptance results](phase-1-acceptance.md).

## Startup and networking

[compose.yaml](../compose.yaml) defines PostgreSQL, a one-shot migration job, FastAPI and Next.js. PostgreSQL must pass `pg_isready`; the migration must exit successfully before FastAPI starts. Frontend startup waits for backend `/ready`. [app.main.ready](../backend/app/main.py) queries the Alembic version table; `/health` is process-only. Readiness currently checks table availability, not whether its revision equals head; the migration service is the startup guarantee.

```mermaid
flowchart LR
  Browser[Browser localhost:3000] --> Next[Next.js frontend:3000]
  Next -->|same-origin /api/v1 rewrite| API[FastAPI backend:8000]
  PG[PostgreSQL postgres:5432] -->|healthy| Migration[Alembic upgrade head]
  Migration -->|completed successfully| API
  API --> PG
  API -->|SMTP 1025| Mailpit[Local Mailpit]
```

Browser JavaScript never resolves Docker hostnames. [next.config.ts](../frontend/next.config.ts) maps `/api/v1/:path*` to the backend service; rewrites are evaluated during build for the standalone artifact. The browser sends cookies to the public frontend origin. PostgreSQL has no published host port. Mailpit is local-only through [compose.override.yaml](../compose.override.yaml), or the explicit [development override](../compose.dev.yaml). Its SMTP/web ports bind to loopback.

[frontend/Dockerfile](../frontend/Dockerfile) has a build stage and a separate runtime stage containing `.next/standalone`. [prepare-standalone.mjs](../frontend/scripts/prepare-standalone.mjs) copies static assets into that artifact. The final image starts `server.js`, rather than issuing the previous unsupported standalone `next start` command. The dev override targets the build stage so `next dev` and source mounts remain available. The runtime image is designed to omit Vitest and other development-only packages; the new image has not been built in this session.

## Configuration and connection management

[Settings.production](../backend/app/core/config.py) validates environment settings and rejects known placeholder secrets or non-HTTPS frontend origins in production. In test mode it calls [require_test_database](../backend/app/core/testing.py), which rejects non-async-PostgreSQL URLs or databases not ending in `_test`. Configuration is process-cached through `settings()`; environment changes require a restart.

[db.session](../backend/app/db/session.py) creates one asynchronous engine with `pool_pre_ping=True` and an `async_sessionmaker` with `expire_on_commit=False`. Its `session()` dependency opens a transaction, commits on success and rolls back on exceptions. Routers and authentication dependencies use `Depends(session, scope="function")`, so transactions finish before success responses or cookies are sent. This requires FastAPI 0.121 or later, as described in the [FastAPI dependency documentation](https://fastapi.tiangolo.com/advanced/advanced-dependencies/).

The dependency is cached within a request so `current()` and a route handler share a session. Test fixtures dispose the pooled engine between event loops. SQLAlchemy sessions are not shared between concurrent requests.

## Models and migrations

[db.models](../backend/app/db/models.py) imports the four model modules to register all 16 business tables. [Entity](../backend/app/db/mixins.py) supplies UUID keys and timezone-aware timestamps. The tables and constraints are documented in [database-design.md](database-design.md) and [erd.md](erd.md).

[0001_foundation.upgrade](../backend/alembic/versions/0001_foundation.py) uses its own frozen model definitions rather than importing live application models. It creates tables and seeds six roles plus two institution administration permissions. [alembic/env.py](../backend/alembic/env.py) bridges the asynchronous engine to Alembic using `connection.run_sync`. Later schema changes must use a new migration; Phase 1.1 does not rewrite revision 0001.

Memberships have a unique `(user_id,institution_id)` pair. `StudentEnrollment` references a membership, so it cannot separately name a conflicting institution. `StudentProfile` stores global education information. A user's email must equal its lowercase/trimmed representation, and both ordinary and functional uniqueness constraints protect it.

## Registration lifecycle and email

[AuthForm](../frontend/src/features/auth/form.tsx) uses React Hook Form/Zod. It passes validated inputs to [api](../frontend/src/services/api.ts). [register](../backend/app/modules/auth/router.py) validates them independently through [Register](../backend/app/modules/auth/schemas.py), normalizes email and hashes the password in a threadpool so Argon2 work does not block the event loop.

```mermaid
sequenceDiagram
  participant UI as Registration form
  participant API as register()
  participant DB as PostgreSQL
  participant SMTP as Mailpit/SMTP
  UI->>API: POST email, names, password
  API->>API: validate and Argon2id hash
  API->>DB: INSERT ON CONFLICT DO NOTHING RETURNING id
  alt newly inserted user
    API->>DB: store hash of random verification token
    API->>SMTP: send verification link
  end
  API->>DB: commit transaction
  API-->>UI: generic 202 response
```

The PostgreSQL upsert prevents simultaneous case-variant registrations from producing a revealing 409 or two accounts. Existing accounts receive the same response and incur password hashing too. `send_token()` stores SHA-256 of a high-entropy opaque token and sends the raw token only in the email. Links use fragments, avoiding ordinary request URL logs. SMTP exceptions become a generic 503, and registration rolls back. SMTP delivery and database commit are not atomic: an email can still arrive before a later commit failure; an outbox is not implemented.

[verify_email](../backend/app/modules/auth/router.py) row-locks the token, checks expiry/consumption and sets `email_verified_at`. Reset follows a similar one-time token path and invalidates outstanding reset links and all sessions. Tokens and password hashes are excluded from [users.public](../backend/app/modules/users/router.py). Docker Uvicorn commands disable access logs; client validation and SMTP errors do not echo secrets.

## Passwords, JWTs and cookies

[core.security](../backend/app/core/security.py) owns the Argon2id `PasswordHasher`, safe verification, opaque random generation, SHA-256 token digests and `access()`. Passwords require 12–128 characters with letters and numbers. The JWT contains `sub`, `sid`, `type`, `iat` and `exp`; it contains no roles or profile data. The default lifetime is 10 minutes.

[login](../backend/app/modules/auth/router.py) uses a dummy hash for unknown/OAuth-only users and generic credential errors. It locks the user while validating and issuing a session. `issue()` stores only the refresh-token digest, binds it to a family, and sends the access and refresh values in HttpOnly cookies. Both use SameSite=Lax, Path=/ and environment-dependent Secure. A readable random `csrf_token` cookie supplies the mutation header.

[current](../backend/app/dependencies/auth.py) calls core.security.decode_access() to validate the HS256 signature, required JWT claims and access type, then loads the corresponding session and user. Revoked/expired sessions and suspended/deactivated users are rejected even if the JWT signature is valid. Token expiry can be recovered by the frontend refresh path; invalid or revoked sessions cannot.

[main.security](../backend/app/main.py) rejects cross-site Fetch Metadata, mismatched Origins and missing/mismatched double-submit CSRF tokens on authenticated mutations. SameSite is an additional protection. The in-memory auth limiter bounds attempts and its key map. It is single-process and currently groups proxied users under the frontend IP; it needs reviewed trusted-client/edge limits before deployment. Forwarded headers are not blindly trusted.

## Rotation, concurrency and revocation

`refresh()` first locates the token, locks its user using [lock_user](../backend/app/modules/auth/service.py), then row-locks/reloads the token. User-level serialization coordinates it with password reset/change, logout, session deletion and deactivation. A new token inherits the family UUID; the previous token is marked consumed.

```mermaid
flowchart TD
  Input[Present refresh cookie] --> Find[Find digest and lock user]
  Find --> Lock[Lock and reload refresh row]
  Lock --> Used{Consumed or revoked?}
  Used -->|yes| Revoke[Revoke family and commit]
  Revoke --> Denied[401: sign in again]
  Used -->|no| Valid{Unexpired and active user?}
  Valid -->|no| Denied
  Valid -->|yes| Rotate[Consume old token and insert successor]
  Rotate --> Cookies[Commit and send new cookies]
```

Reuse revocation deliberately commits before raising 401; otherwise the exception would roll it back. Two simultaneous requests presenting the same raw token are treated strictly: one rotates, the other triggers family revocation. The browser avoids ordinary accidental reuse using a shared pending refresh promise, and Web Locks across tabs when supported. It also notices a changed CSRF cookie before rotating again. Unsupported Web Locks clients must still avoid concurrent cross-tab refresh; the server never weakens reuse detection with a grace window.

Logout revokes one family; password change/reset and deactivation revoke every family. Revocation does not require waiting for access JWT expiry because `current()` consults PostgreSQL. Refresh rows remain until an operational retention policy is implemented.

## Roles and institution isolation

`verified()` gates institution operations on email verification. `is_platform()` reads a protected platform role assignment, not a JWT or user-supplied claim. `authorize()` joins active memberships to membership roles, role permissions and permissions, always filtering both user and target institution IDs. A role in institution A supplies no authority in B.

[get_membership](../backend/app/modules/institutions/router.py) row-locks the target and authorizes against the target's institution before approval, rejection or role replacement. Public registration cannot accept role fields; role input excludes platform_admin, and self role changes are denied. Membership status changes reject already-decided requests. `join()` also locks the user to avoid concurrent creation of duplicate global student profiles.

[administration.decide](../backend/app/modules/administration/router.py) requires a platform administrator, locks a pending institution review and approves/rejects it. Approval grants the requester an active institution-admin membership for that institution. No public endpoint grants a platform role. Development bootstrap is interactive; the acceptance seed refuses any non-test environment/database.

Member lists omit phone, email, date of birth and enrollment details. The frontend's protected components improve navigation but are not the authorization boundary. Database administrators can bypass these application rules; database access must stay restricted.

## Frontend state and API communication

[Providers](../frontend/src/components/providers.tsx) creates a browser QueryClient. `api()` sets same-origin credentials and the CSRF header, coordinates refresh and retries an unauthorized private request once. It converts non-JSON proxy failures to a generic error rather than rendering raw HTML/error details. Authentication tokens are never stored in localStorage.

A successful login clears prior-user query caches. Profile saving invalidates `/users/me`. Logout, password change and deactivation clear private caches and navigate to login. [Protected](../frontend/src/components/protected.tsx) withholds children while authentication is pending or failed. Institution/admin pages call real APIs and display server denials; public navigation links remain visible regardless of role.

## Automated testing architecture

[compose.test.yaml](../compose.test.yaml) is standalone and must use the explicit `campus-acceptance` project. It has no host ports or development named volumes. Two tmpfs PostgreSQL services prevent pytest schema cleanup from disrupting browser tests: `campus_unit_test` for backend tests and `campus_test` for the live app. Mailpit and both application services are real processes in the browser stack.

[tests/conftest.py](../backend/tests/conftest.py) validates TEST_DATABASE_URL before importing the application, forces test environment, validates the actual engine again, resets the dedicated schema, applies Alembic, resets rate limits and mocks only SMTP for API integration tests. Each test starts from its own migration baseline. [test_acceptance](../backend/tests/test_acceptance.py) adds authentication, CSRF, token expiry, concurrency, redaction, SMTP rollback and migration round-trip/metadata tests; [test_tenancy](../backend/tests/test_tenancy.py) checks scoped mutations, immediate permission loss and institution review. Original integration cases cover multiple memberships/roles and deactivation.

The live stack runs [seed_acceptance.main](../backend/scripts/seed_acceptance.py), which accepts only APP_ENV=test and a `_test` database. It creates a fictional reviewer and institution. [auth.spec.ts](../frontend/e2e/auth.spec.ts) registers a fictional student, retrieves the real Mailpit message, verifies, logs in, submits academic details, switches to an independent administrator browser context, approves, logs the student back in, checks status, edits profile, logs out and verifies blocked access. Additional browser cases check invalid input and unauthorized APIs. Sensitive traces/screenshots are disabled.

[playwright.config.ts](../frontend/playwright.config.ts) fails closed without explicit isolated-stack variables. [scripts/test-acceptance.sh](../scripts/test-acceptance.sh) orchestrates both suites and cleans only that explicit test project. Test failures propagate as a nonzero exit. No SQLite substitute is used. See [phase-1-acceptance.md](phase-1-acceptance.md) for executed versus blocked checks.

## Phase 1.2 testing update

The root test fixture no longer imports the application engine for unit-only execution. A session-scoped migrated baseline preserves default roles/permissions; function-scoped cleanup truncates only business tables. New concurrency tests synchronize at real insert/row-lock boundaries and assert persisted invariants. The isolated live database now uses its own named test volume for recreation probes; unit database storage remains disposable. Full runs validate the test-volume project label before fresh-start cleanup. No development volumes are touched.

The readable test catalog, eleven runnable lab exercises, measured frontend coverage and exact blocked-versus-executed results are in [test strategy](test-strategy.md), [testing lab](testing-lab.md) and [acceptance report](acceptance-report.md). The initial frozen migration is unchanged. Actual inventory is 16 named business tables and the Alembic version table.
