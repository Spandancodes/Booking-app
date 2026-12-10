# Development progress

## Historical Phase 1 evidence

The original module implemented identity, institutions and access control only. Earlier sessions passed frontend checks and three unit tests. On December 10, Docker services started, migration execution completed, backend readiness returned ready, and the frontend login page/API proxy returned 200. The user also confirmed Mailpit delivery. These were smoke checks, not full acceptance tests.

## Phase 1.1 — December 11

Repository code, models, frozen migration, routers, frontend, Compose variants and documentation reviewed. Original test.py preserved. Added standalone test infrastructure with separate migrated PostgreSQL databases for pytest and the live browser stack; fail-closed URL/engine validation; reusable fixtures; expanded authentication/tenancy/migration cases; and a complete real-Mailpit student/admin browser journey.

Fixed transaction timing, concurrent duplicate registration, event-loop blocking password work, session-revocation races, academic-profile creation races, cross-site mutation checks, bounded limiter storage, SMTP error handling, previous-user query-cache retention, profile invalidation, raw proxy error rendering and standalone frontend packaging. No new product module or schema migration was introduced.

Frontend lint, TypeScript, 6 unit tests in 5 files and production build passed. Compose variants, Python syntax, shell syntax and diff whitespace checks passed. Full backend and E2E attempts were blocked by Docker socket permissions; native pytest could not start because dependencies were missing, and uv installation failed PyPI DNS resolution. Playwright discovered three cases but did not execute them. Dependency audit completed with the three existing package findings; targeted patched installation failed registry DNS resolution. The findings remain unresolved.

See [acceptance results and commands](phase-1-acceptance.md), [dependency review](dependency-security.md) and [engineering walkthrough](engineering-walkthrough.md). Phase 1 is not accepted until mandatory backend/browser checks pass. Google OAuth remains live-unverified. Production child-data, consent and deployment requirements remain outstanding. Development persistence and hot reload were not revalidated in this session. The existing development PostgreSQL volume was not deleted or modified by test cleanup.
