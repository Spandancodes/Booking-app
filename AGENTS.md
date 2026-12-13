# Repository guidance

Implement Phase 1 only: identity, institutions, membership and access control. Preserve test.py.
Use async SQLAlchemy and explicit transactions. Enforce permissions server side; never trust role claims from clients.
Never log credentials or email action tokens. Browser sessions use HttpOnly cookies, with CSRF checks on mutations.
Use only a separate PostgreSQL database whose name ends in `_test` for destructive integration tests.
Run backend pytest, frontend lint/typecheck/build and E2E before reporting success. Record unavailable checks honestly.
Do not add future product modules. Do not use SQLite as a substitute for PostgreSQL tests.

Use `./scripts/test-acceptance.sh` for the isolated suite. Explicitly select compose.test.yaml and project campus-acceptance; never merge development configuration into tests. Do not run parallel pytest processes against the same database. Acceptance-only credentials must remain guarded by APP_ENV=test and a `_test` database.

Phase 1.2 commands: `./scripts/test-acceptance.sh --category unit` and the full entrypoint write ignored .artifacts evidence. Unit-only native tests require no PostgreSQL; DB fixtures must fail closed without TEST_DATABASE_URL. Never count Playwright discovery as execution. Keep the dated Phase 1.1 report historical and update docs/acceptance-report.md with current evidence.
