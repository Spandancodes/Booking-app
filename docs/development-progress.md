# Development progress

## Implemented

Monorepo structure; Docker base and development override; PostgreSQL 17 private persistent storage and health checks; migration startup dependency; 17 SQLAlchemy tables with initial frozen migration; default roles and permissions; scoped membership authorization; email/password authentication; email verification/reset over SMTP; cookie sessions and CSRF checks; rotating refresh families and reuse revocation; profile/session/account APIs; institution registration, review, membership requests, decisions and role assignment; connected account/onboarding/admin UI; fictional seed and interactive development bootstrap; initial tests and documentation.

## Verification actually performed

- Repository inspected: only test.py existed; preserved.
- `python3 -m compileall -q backend`: passed syntax compilation.
- `docker compose config --quiet`: passed.
- `docker compose -f compose.yaml -f compose.dev.yaml config --quiet`: passed.
- Docker daemon inspection: denied access to socket; containers and migrations not run.
- `uv sync`: failed resolving pypi.org; backend dependencies unavailable.
- Frontend dependency installation eventually succeeded using a writable cache; package-lock.json created.
- Frontend `npm run typecheck`: passed.
- Frontend `npm run lint`: passed; initial style warnings corrected.
- Frontend `npm test`: 3 tests passed (registration validation, profile editing, protected content).
- Final frontend production build: `npm run build -- --webpack` passed for all 15 application routes plus not-found. Build script now uses webpack. The repeat Turbopack build failed on sandbox port-binding restrictions; webpack completed successfully.
- Final lint and typecheck passed. Playwright `--list` discovered 3 E2E tests; this is discovery, not execution.
- `npm audit`: reported 3 findings in development test tooling (1 moderate, 2 critical). An attempted Vitest upgrade failed resolving registry.npmjs.org/rolldown; remediation remains required.
- `docker compose up --build`: failed connecting to the Docker daemon before image build.

## Incomplete and unverified

This phase is **not complete against the acceptance criteria**. Backend and E2E tests have been authored but not executed. PostgreSQL migration correctness, backend runtime behavior, persistence and E2E acceptance remain unverified; frontend compilation/lint and unit tests have passed. Test coverage is initial rather than exhaustive: migration downgrade/upgrade round trips and concurrency cases still need expansion. PostgreSQL membership/multiple-role tests and the Mailpit-backed browser onboarding flow are authored but unexecuted. Google OAuth is configuration-gated (503 without credentials); its state/PKCE flow and refusal to auto-link local accounts are implemented but unverified against Google. Child eligibility/guardian consent workflows remain a production blocker. The UI has basic accessible forms and status messages but still needs browser accessibility review and richer session-expiry handling. Role assignment is available through the API but not yet exposed in the member management UI.

No future product modules have been implemented.

## Local SMTP fix

The base backend defaulted to SMTP_HOST=mailpit while Mailpit was only available with the explicit development override. Added an automatic local compose.override.yaml so the normal Docker Compose command also starts Mailpit. Both local configurations expose SMTP on 127.0.0.1:1025 for host-run FastAPI. Documented Docker versus host SMTP names. Runtime verification remains blocked by Docker socket permissions in this session.
