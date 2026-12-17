# Test strategy through Phase 2C

This is a risk-based testing pyramid: cheap pure logic first, real PostgreSQL integration for security/integrity, a small browser suite for cross-service journeys, then infrastructure and audits. A test name or high coverage number is not execution evidence. See [acceptance-report.md](acceptance-report.md).

## Coverage matrix

“Retained” means meaningful assertions preserved, not previously proven passing backend tests.

| Requirement | Engineering risk | Existing test | Missing coverage | Testing strategy | Priority |
|---|---|---|---|---|---|
| Password policy / validation | Unsafe hash handling and boundary errors | Basic verification retained | Salts, malformed hashes, 12/128 and academic boundaries added | Unit / parametrization | P1 |
| JWT claims | Forged or malformed identity accepted | Expiry and invalid token API cases retained | Pure controlled-clock claims, signature, tampering and type cases added | Unit + HTTP regression | P0 |
| REG-01–10 registration | Race duplicates, enumeration and partial commit | Generic duplicate and SMTP rollback retained | Multi-request synchronized races, DB storage/redaction and missing fields added | HTTPX + real PostgreSQL | P0 |
| Verification / recovery | Reusable/expired action links and stale sessions | Single-use and expiry integration retained | Full browser recovery added | API security + Mailpit E2E | P0 |
| TOK-01–09 tokens | Replay compromises unrelated sessions | Rotation and strict replay cases retained | Selective families, hashes, malformed tokens and larger synchronized refresh added | Independent clients + database state | P0 |
| Session lifecycle | Wrong session revoked or JWT remains authorized | Owner-only delete and logout retained | Two sessions, unrelated family survival and real browser revocation added | API + two browser contexts | P0 |
| Tenant RBAC | Cross-tenant writes and privilege escalation | Own/cross-institution and revoked admin retained | Organizer/student/platform decision tables and unchanged audit/role state added | Real permission joins / PostgreSQL | P0 |
| MEM-01–14 lifecycle | Invalid transitions, contradictory decisions or audit duplication | Request/approve/reject retained | Concurrent approve/reject, terminal states, duplicate joins and role side effects added | State transitions + row-lock race | P0 |
| CSRF / cookies | Browser-triggered writes and exposed credentials | Origin/header and Secure attributes retained | Unchanged DB on rejection, scope/expiry and second-origin browser exercise added | HTTPX plus real browser | P0 |
| Migrations / constraints | Schema drift and lost integrity | Round trip and metadata comparison retained | SQLSTATE assertions, schema inventory and repeated-head preservation added | PostgreSQL + Alembic | P0 |
| Frontend forms / private state | Double submission, confusing failures and account-data reuse | Six previous unit cases retained | Pending/errors, academic forms, admin refresh, logout and API retry cases added | Vitest + RTL; network boundary only mocked | P1 |
| Critical browser journeys | Integration fails despite unit success | Onboarding, denied navigation and invalid auth extended | Recovery, selective revocation and user switching added | Six real-service Playwright cases | P0 |
| Infrastructure | False readiness, data loss and broken watchers | Compose validity and historical smoke checks | Isolated persistent sentinel, container recreation and disposable-source watcher probes added | Compose + Python/shell | P0 |
| Supply chain | Vulnerable testing/runtime dependencies | Historical three package findings reviewed | Controlled Vitest/coverage upgrade; standalone audit attempts recorded | npm audit / pip-audit + regression | P1 |

## Isolation and pyramid

Unit tests import no engine and need no database connection. Root conftest configures a harmless test-only placeholder when TEST_DATABASE_URL is absent; a database fixture refuses to operate without a real explicit URL, verifies the actual engine and `current_database()`, and requires `_test`. Migration fixtures preserve default roles/permissions, clean business tables between tests, dispose connection pools between loops and restore head after migration cases. There is no SQLite substitute. Run one pytest process per database.

API tests use real JWTs/passwords/transactions. Only SMTP is mocked there, allowing deterministic link/error tests without sending actual external email. Playwright instead uses actual SMTP delivery to Mailpit and all real application services. Do not mock authentication or a repository to prove DB integrity. Permission decisions are tested as PostgreSQL joins because they are not isolated pure Python business rules.

Primary pytest categories are mutually exclusive: unit, migration, database, api, security and concurrency. Category assignment is centralized in conftest; case_id is stored in JUnit properties. Parametrized IDs and nodeids identify each executable variant. All mandatory failures produce a nonzero command exit. No skipped test is silently treated as acceptance.

There are 16 named business tables plus alembic_version, not 17 business tables as earlier prose stated. The schema test asserts exact names. There is one migration revision; repeated-head preservation is testable, while preservation across a future schema-changing revision requires a new fixture.

## Business contracts, not invented requirements

Registration returns generic 202 for existing and new emails. Unverified users may log in but verification-gated mutations return 403. Wrong JWT signature/claims and invalid sessions return 401. A correctly signed malformed session identifier now fails closed rather than raising an unexpected Python error. Membership decisions require pending status; repeated/terminal decisions return 409.

Two simultaneous presentations of the same refresh token are deliberately strict: exactly one rotation can initially succeed; later reuse revokes that family, including its newest JWT-backed session. Other families must remain valid. The browser coordinates ordinary refreshes; unsupported cross-tab clients still need care. Revocation affects the next API access because current() consults PostgreSQL, not because JWT signatures can be erased.

No issuer/audience policy, password confirmation form, DOB input or new student-only protected resource is invented. MEM-12 is verified as approved membership visibility and continued denial of administrative data; no new capability is created. Live Google integration and production TLS browser enforcement remain configuration-dependent.

## Execution commands

All commands below start at repository root unless explicitly changing directories.

```sh
# Convenient ordered suite, sanitized logs and category results:
./scripts/test-acceptance.sh
./scripts/test-acceptance.sh --category concurrency
./scripts/test-acceptance.sh --keep

# One backend test (real isolated PostgreSQL):
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm backend-tests pytest tests/test_sessions.py::test_selective_revocation_preserves_current_session -q
# One file / all backend tests:
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm backend-tests pytest tests/test_constraints.py -q
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm backend-tests pytest -q
# Unit tests need installed dependencies, but no PostgreSQL:
cd backend
uv sync
uv run pytest tests/unit -q
cd ..

# Frontend, one file, coverage and regression:
npm --prefix frontend test
npm --prefix frontend test -- src/services/api.test.tsx
npm --prefix frontend test -- --coverage
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run build
python3 scripts/demonstrate-refresh-regression.py

# Live isolated browser stack:
docker compose -p campus-acceptance -f compose.test.yaml up --build -d --wait backend frontend
docker compose -p campus-acceptance -f compose.test.yaml run --build --rm e2e
# Headed Chromium in the container's virtual display:
docker compose -p campus-acceptance -f compose.test.yaml run --rm e2e xvfb-run -a npm run test:e2e -- --headed
# Interactive UI at http://localhost:9323; loopback only:
docker compose -p campus-acceptance -f compose.test.yaml run --rm -p 127.0.0.1:9323:9323 e2e xvfb-run -a npm run test:e2e -- --ui --ui-host=0.0.0.0 --ui-port=9323
# Only this isolated project is stopped:
docker compose -p campus-acceptance -f compose.test.yaml down --remove-orphans
```

The headed container uses Xvfb, not a native Mac browser window; the UI command provides visual inspection. Ordinary automated runs publish no test application ports. The harness validates the test-volume label before removing it for a fresh full run; it never merges compose.dev.yaml or touches postgres_data. --keep leaves isolated resources for debugging. Source watcher experiments modify disposable source copies only.

## Coverage and evidence

pytest-cov and matching Vitest V8 tooling produce branch/statement/line reports. No arbitrary 100% threshold is configured. Frontend coverage includes services, features and Protected; it excludes app pages and framework internals. Several existing components are single-line functions, making line coverage especially misleading. Missing critical backend/browser execution is tracked separately from percentages.

.artifacts contains JUnit reports, per-stage logs, summary.json, local-results.json and a negative-control result. New runs replace their own reports; do not interpret an old artifact as a new pass. `scripts/record-validation.py` records independent local checks even if Docker preflight blocks the mandatory suite. Unit-test report creation is not evidence of real-browser execution.

## Phase 2A additions

Run the same isolated entrypoint. The category hook now includes test_event_api.py. Tests run on the same two isolated databases sequentially, with the browser stack separate. The session fixture snapshots the 17 actual seed rows after migration and restores them after truncation. The tenant fixture uses the real permission grants. The original exact inventory and permission checks now include the four new tables and eight new grants. The 0001 downgrade test independently checks the old inventory count and original grants.

| Suite | New risk coverage |
|---|---|
| unit | Aware time ranges, age, team capacity, slug policy, transitions and edit eligibility |
| migration | Upgrade and downgrade with retained institution and user, seed idempotence and role scope |
| database | CHECK, unique, composite and foreign key failures, tree cycles and interval containment |
| api | Draft CRUD, pagination, categories, venue capacity and locked states |
| security | Anonymous users, guessed IDs, mass assignment, CSRF, permission revocation and no-write evidence |
| concurrency | Same-version edits through two independent requests, one committed winner and one audit |

Publication races and browser event journeys require the later lifecycle and UI. Tests of the pure graph do not prove the existence of lifecycle handlers.

## Phase 2B additions

The acceptance entrypoint discovers policy, migration, security, concurrency and API cases through the existing pytest category hook. test_lifecycle_api.py belongs to the API group. Concurrent cases use separate database sessions inside a single pytest process. Vitest and Playwright discover event cases alongside the existing tests. One worker runs Chromium with independent browser contexts. The live seed is guarded by APP_ENV=test and the dedicated database suffix.

First-pass JUnit reports for frontend and browser are retained as frontend-first.xml and browser-first.xml before the regression overwrites the default output names. Compare (classname, name) multisets with the 2A baseline, including parameterized variants. Compare the sum of backend categories to the regression inventory. Never sum the repeated execution into the distinct total. See [workbook exercises 20–25](testing-lab.md) for focused commands and expected outcomes.

## Phase 2C risk-based verification

Add the storage layer to the serial runner. Unit exercises cover deterministic policy and validation. The database layer isolates actual SQLSTATEs. API and security layers verify committed state, protected projections and lifecycle behavior. Concurrency tests use independent request sessions against real PostgreSQL and avoid assuming which legal writer wins. Storage tests replace only the local root with a fresh temporary directory and deliberately inject faults. Live Chromium exercises the actual storage volume, SMTP and same-origin proxy.

The runner verifies the isolated project label before removing either test volume. Both development volumes remain outside this project. The live probe compares a committed sentinel and uploaded content across service recreation. The final [inventory check](../scripts/compare-inventory.py) compares all 231 earlier case identities with current JUnit data plus repeats. It runs after successful mandatory stages. The acceptance report distinguishes stage failures, initial troubleshooting and final results. Counts and branch coverage alone cannot establish authorization or storage safety.

## Phase 2D and 2E regression gates

[Hardening](phase-2d-acceptance.md) compared full case identities with phase2c-inventory.json. The [program suite](phase-2e-acceptance.md) compares against phase2d-inventory.json. scripts/compare-inventory.py uses multisets of JUnit class and test names per layer. An increased count cannot conceal a missing older case. It also compares the backend category union against one full Pytest run and both browser and component inventories against independent reruns. Run ./scripts/test-acceptance.sh from the root. The full suite and category commands share artifacts and the isolated test database, so run them sequentially.

Use Pydantic tests for hostile inputs, direct PostgreSQL transactions for composite references and unique keys, HTTPX for role boundaries and concurrent commits, and actual Chromium for navigation, scheduling and cross-account visibility. Vitest isolates error recovery and cache invalidation. A verified portrait uploaded through the browser must survive backend and database recreation and be returned byte-for-byte through the frontend proxy. Audit and infrastructure failures block acceptance independently of test counts. No live performer, production account or real student data is required.

## Discovery regression strategy

Compare the multiset of suite, class and case names against scripts/phase2e-inventory.json after the same evidence redaction on both sides. The runner retains first-pass XML before independent repeat passes. A new test cannot compensate for a missing earlier case. Native validation and SQL compilation supplement PostgreSQL 17 execution. Counts from Playwright listing establish inventory only.

The database fixture checks the actual PostgreSQL target, requires a separate _test database, and serially restores migrations and seed data. The runtime stack uses campus_phase3_test. Destructive fixtures use campus_phase3_unit_test in another service. Use only the isolated runner. See [current evidence](acceptance-report.md).
