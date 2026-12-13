# Development progress

## Historical Phase 1 evidence

The original module implemented identity, institutions and access control only. Earlier sessions passed frontend checks and three unit tests. On December 10, Docker services started, migration execution completed, backend readiness returned ready, and the frontend login page/API proxy returned 200. The user also confirmed Mailpit delivery. These were smoke checks, not full acceptance tests.

## Phase 1.1 — December 11

Repository code, models, frozen migration, routers, frontend, Compose variants and documentation reviewed. Original test.py preserved. Added standalone test infrastructure with separate migrated PostgreSQL databases for pytest and the live browser stack; fail-closed URL/engine validation; reusable fixtures; expanded authentication/tenancy/migration cases; and a complete real-Mailpit student/admin browser journey.

Fixed transaction timing, concurrent duplicate registration, event-loop blocking password work, session-revocation races, academic-profile creation races, cross-site mutation checks, bounded limiter storage, SMTP error handling, previous-user query-cache retention, profile invalidation, raw proxy error rendering and standalone frontend packaging. No new product module or schema migration was introduced.

Frontend lint, TypeScript, 6 unit tests in 5 files and production build passed. Compose variants, Python syntax, shell syntax and diff whitespace checks passed. Full backend and E2E attempts were blocked by Docker socket permissions; native pytest could not start because dependencies were missing, and uv installation failed PyPI DNS resolution. Playwright discovered three cases but did not execute them. Dependency audit completed with the three existing package findings; targeted patched installation failed registry DNS resolution. The findings remain unresolved.

See [acceptance results and commands](phase-1-acceptance.md), [dependency review](dependency-security.md) and [engineering walkthrough](engineering-walkthrough.md). Phase 1 is not accepted until mandatory backend/browser checks pass. Google OAuth remains live-unverified. Production child-data, consent and deployment requirements remain outstanding. Development persistence and hot reload were not revalidated in this session. The existing development PostgreSQL volume was not deleted or modified by test cleanup.

## Phase 1.2 — December 14

Expanded risk-based unit, API, constraint, concurrency, tenant, frontend and six-journey browser coverage. Unit fixtures no longer need PostgreSQL; DB fixtures preserve migration catalogs, validate the actual connection, clean business data and restore migration head. Added SQLSTATE checks, barriers at real database operations, family/session isolation, terminal membership decisions and private state assertions. Added a shared JWT decoder to fail closed on malformed identifier claims, bounded test-only PostgreSQL waits and accessible session labels.

Added isolated persistent-sentinel/recreation and disposable-source hot-reload probes, ordered evidence-producing acceptance runner, eleven practical lab exercises and per-test traceability. No development volume or original test.py was changed. Actual schema inventory is 16 business tables plus alembic_version; older prose called these 17 business tables.

Latest frontend result: 26 passed, zero failed/skipped; lint/typecheck/build passed. Selected scope: 87.78% statements, 75.19% branches, 82.14% functions, 100% lines (49 highly compressed source lines; not proof of completeness). A temporary-copy negative control successfully made exactly the refresh-coordination regression test fail.

Vitest/mocker/coverage upgraded together to 4.1.12; tinypool no longer in lockfile. Installer reported zero vulnerabilities; later standalone audits failed DNS resolution and Python audit/tool installation remains blocked. Full acceptance stops at denied Docker socket access; six browser cases are discovered, not executed. See [authoritative latest acceptance](acceptance-report.md). Phase 1 remains unaccepted.
