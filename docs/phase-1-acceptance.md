# Phase 1.1 acceptance report

Historical December 11 snapshot. See [the current Phase 1.2 report](acceptance-report.md) for newer code, dependency remediation and execution results.

Report date: 2026-12-11 (Asia/Kolkata). **Phase 1 remains NOT ACCEPTED.** No Phase 2 code was added. Original `test.py` has no diff. Earlier sessions verified development container startup, backend readiness, login-page rendering, API proxying and local email delivery. Those smoke checks do not validate the newly changed backend/runtime images or replace the mandatory suite.

## Latest execution evidence

| Command/check | Result in this session |
|---|---|
| `python3 -m compileall -q backend` | Passed Python syntax compilation; not import/runtime validation |
| `npm --prefix frontend run lint` | Passed; final result below includes no warnings |
| `npm --prefix frontend run typecheck` | Passed |
| `npm --prefix frontend test` | Passed: 6 tests in 5 files, including prior-user cache clearing |
| `npm --prefix frontend run build` | Passed webpack compilation, TypeScript, static generation and postbuild standalone asset packaging |
| `docker compose config --quiet` | Passed |
| `docker compose -f compose.yaml -f compose.dev.yaml config --quiet` | Passed |
| `docker compose -p campus-acceptance -f compose.test.yaml config --quiet` | Passed |
| `sh -n scripts/test-acceptance.sh` / `git diff --check` | Passed |
| Full backend suite through isolated Compose | Blocked before tests: Docker socket permission denied |
| Native `backend/.venv/bin/python -m pytest -q backend/tests` with test URL | Blocked: pytest not installed |
| `uv sync --project backend` with writable cache | Failed fetching PyJWT from PyPI: DNS lookup failure |
| E2E through isolated Compose | Blocked before runner: Docker socket permission denied |
| Playwright `--list` with isolated variables | Passed: 3 browser tests discovered; not executed |
| `npm audit --json` | Completed: 3 vulnerable package entries, 1 moderate / 2 critical |
| `npm audit --omit=dev --json` | Failed resolving npm registry; no clean production audit claim |
| `npm install --save-dev vitest@4.1.12` | Failed resolving npm registry; existing lockfile retained |

## Acceptance matrix

“Authored” means an automated case exists but has not passed in this session. “Blocked” describes infrastructure failure, not a passing or failing feature assertion.

| Feature | Implementation status | Test status | Discovered issues | Fixes applied | Remaining blockers |
|---|---|---|---|---|---|
| Test database isolation | Implemented, fail-closed | Compose syntax verified; PostgreSQL blocked | Previous fixture set env after possible engine import and silently skipped | Validate URL before imports and actual engine before cleanup; dedicated `_test` services, credentials and tmpfs | Docker access; run complete suite |
| Migrations and constraints | Existing frozen revision preserved | Round trip and metadata comparison authored, blocked | No executable baseline acceptance previously | Reapply migrations for every test; check seeded roles and metadata | PostgreSQL execution |
| Registration / duplicates | Implemented, hardened | Concurrent/case-insensitive and invalid-input cases authored, blocked | Concurrent registration could expose conflict; synchronous hashing blocked event loop | PostgreSQL upsert, generic response and threadpool hashing | Backend runtime validation |
| Verification / reset / email | Implemented, hardened | One-use, expired token, reset revocation, SMTP rollback/redaction cases authored, blocked | SMTP exceptions were uncaught; registration could expose raw exception details | Generic 503 with rollback; email action tokens hashed | Live SMTP/browser rerun |
| Login / JWT / cookies | Implemented | Invalid credentials, signature/expiry and Secure/HttpOnly/SameSite cases authored, blocked | Transactions could commit after success/cookies had been sent | Function-scoped transaction dependency, minimum FastAPI 0.121 | Backend dependencies and test execution |
| Refresh / concurrency | Implemented, hardened | Rotation, concurrent reuse and expiry cases authored, blocked; frontend refresh test passed | Revocation could race new token issuance; tabs lacked coordination | User-row locking, strict family revocation, Web Locks and cookie-generation detection | PostgreSQL concurrency validation; unsupported-browser multi-tab review |
| Logout / password change / sessions / deactivation | Implemented, hardened | Backend cases authored, blocked | Concurrent refresh could outlive revocation; stale private caches | Serialize user session changes; clear cache and route to login | Backend + browser acceptance |
| CSRF / rate limits | Implemented, hardened | Missing/mismatched header, foreign origin, cross-site and rate-limit cases authored, blocked | No Fetch Metadata check; limiter map could grow past bound | Cross-site rejection; cap map; exempt logout/refresh from account-attempt bucket | Single-worker/proxy IP limit design before deployment |
| Scoped roles / multi-tenancy | Implemented | Approval/rejection, role escalation, cross-tenant mutations, revoked memberships and suspended users authored, blocked | Existing coverage was incomplete | Expanded API regression coverage; backend retains authorization boundary | PostgreSQL suite |
| Institution verification | Implemented | Approve/reject, duplicate decision and grant scope authored, blocked | No automated review-path acceptance | Real role/membership fixtures and audit assertions | PostgreSQL suite |
| Frontend forms, cache and API client | Implemented, hardened | Unit tests, lint/typecheck/build verified | Previous-account query data survived login; raw HTML proxy errors; profile cache stale | Clear private caches, invalidate profile, safe errors and coordinated refresh | Full real-browser run |
| Complete student-to-admin journey | Implemented test harness | 3 Playwright tests discovered; execution blocked | Previous browser journey stopped before administrator approval/logout | Real Mailpit, independent admin context, approval, re-login, profile persistence and protected access checks | Docker + browser image installation |
| Docker runtime / persistence / hot reload | Configuration updated | All config variants verified; runtime checks blocked | Standalone launch warning; full dev dependencies in frontend image | Separate standalone runtime, packaged static assets; dev explicitly targets build stage | Rebuild/recreate readiness, SMTP, persistence and hot-reload checks |
| Dependency security | Investigated; unresolved | Audit findings verified; patched installation blocked | Vitest/mocker/tinypool advisories | Runtime image excludes full dev node_modules by design; no force-upgrade | Registry access; install patched set and rerun checks |
| Google OAuth | Configuration-dependent | Live Google integration explicitly UNVERIFIED; disabled/state tests authored | No credentials available for acceptance | Preserve config gate, state + PKCE, verified userinfo and refusal to auto-link | Google credentials and live callback validation |
| Child data / guardian consent / deployment | Outstanding launch requirements | Not accepted for production | Eligibility, consent, retention and deployment policies unresolved | Private data defaults and documented launch gates retained | Policy/legal review and implementation before launch |

## Run the mandatory suite

```sh
# From repository root; Docker must be available.
./scripts/test-acceptance.sh
```

The script uses only `docker compose -p campus-acceptance -f compose.test.yaml`. It runs pytest on `campus_unit_test`, then a real frontend/backend/Mailpit browser stack using `campus_test`. Neither uses `postgres_data`. Cleanup removes only the isolated project, never development volumes.

To inspect failures manually:

```sh
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm backend-tests
docker compose -p campus-acceptance -f compose.test.yaml up --build -d backend frontend
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm e2e
docker compose -p campus-acceptance -f compose.test.yaml logs backend frontend
# Stop only the isolated environment when finished:
docker compose -p campus-acceptance -f compose.test.yaml down --remove-orphans
```

Do not run browser tests against the development stack by setting only a flag. Use the complete isolated stack, its seed and its Mailpit. For native pytest, create a dedicated `_test` database with a role that has no development database permissions, then supply TEST_DATABASE_URL. The fixture resets its entire public schema and deliberately refuses a missing or unsafe URL. Do not run multiple pytest processes on the same test database.

After tests become available, verify the existing development setup separately: check PostgreSQL health, migration exit code, `/ready`, frontend proxy and Mailpit. Record a read-only snapshot of existing database IDs/counts before `docker compose up -d --force-recreate postgres`, then compare after readiness. Do not use `down -v`. Verify hot reload through the explicit development override with a reversible text edit and restore it afterward. These operations were not performed in this session because Docker access was denied.
