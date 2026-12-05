# Repository guidance

Implement Phase 1 only: identity, institutions, membership and access control. Preserve test.py.
Use async SQLAlchemy and explicit transactions. Enforce permissions server side; never trust role claims from clients.
Never log credentials or email action tokens. Browser sessions use HttpOnly cookies, with CSRF checks on mutations.
Use only a separate PostgreSQL database whose name ends in `_test` for destructive integration tests.
Run backend pytest, frontend lint/typecheck/build and E2E before reporting success. Record unavailable checks honestly.
Do not add future product modules. Do not use SQLite as a substitute for PostgreSQL tests.
