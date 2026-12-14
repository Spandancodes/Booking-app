# Phase 2A acceptance report

December 15, 2026 · Asia/Kolkata

**Phase 2A backend foundation passed isolated acceptance.** The full `./scripts/test-acceptance.sh` run exited 0 with all 27 stages passing. A subsequent comparison of JUnit class and case names against the saved baseline found all 149 Phase 1 cases. The earlier Phase 1.2 report is retained below.

| Layer | Phase 1 | Added in 2A | Total | Passed | Failed | Skipped | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unit | 44 | 23 | 67 | 67 | 0 | 0 | 0 |
| Migration | 2 | 1 | 3 | 3 | 0 | 0 | 0 |
| PostgreSQL constraints | 4 | 2 | 6 | 6 | 0 | 0 | 0 |
| API | 16 | 4 | 20 | 20 | 0 | 0 | 0 |
| Security | 42 | 5 | 47 | 47 | 0 | 0 | 0 |
| Concurrency | 9 | 1 | 10 | 10 | 0 | 0 | 0 |
| Frontend unit and component | 26 | 0 | 26 | 26 | 0 | 0 | 0 |
| Chromium | 6 | 0 | 6 | 6 | 0 | 0 | 0 |
| **Distinct cases** | **149** | **36** | **185** | **185** | **0** | **0** | **0** |

The repeated regression passed 153 backend tests, 26 Vitest cases and six Chromium journeys. Both frontend runs passed lint, typecheck, production build and standalone packaging. Infrastructure passed clean startup, readiness, proxy and Mailpit checks, sentinel creation, backend and PostgreSQL recreation and persistence, both hot-reload checks and runtime restoration. Full and production npm audits and pip-audit passed. The local unpublished package remains outside PyPI advisory coverage.

## What changed since Phase 1

- Revision 0002 extends the 16 business tables and Alembic tracking table to 20 business tables plus tracking. It adds events, venues, categories and event_categories. The live probe verified campus_test at 0002. Destructive pytest work used campus_unit_test. The populated upgrade, downgrade, re-upgrade, idempotent seed and metadata checks passed. Neither the development volume nor test.py nor migration 0001 was changed.
- Existing inventory assertions now check the exact expanded table and permission sets. The tenant fixture no longer grants every permission to institution administrators. Tests use migrated permissions and restore categories between cases. No original test was removed.
- The preimplementation unit attempt stopped at collection because the events package was missing. This was an expected test-first setup result. All subsequent isolated categories and the full run passed. No unresolved 2A suite blockers remain.
- Local evidence includes `.artifacts/phase1-baseline/`, `.artifacts/phase2a-comparison.json`, `.artifacts/summary.json`, JUnit XML and stage logs. The later run replaces the Phase 1 working logs. Backend coverage tooling reported 893/1099 statements and 87/218 branches across the application. Passing tests do not establish complete path coverage.

## Milestone boundary

The browser cases exercise existing Phase 1 journeys. The 2A API tests use real FastAPI handlers and PostgreSQL. Approval actions, publication, public event discovery, event UI and browser journeys, organizer assignment, sub-event authoring, schedules, eligibility enforcement, invitations and media remain later work. Their tests are outside the 2A denominator. Google OAuth live verification, production HTTPS, child safety, guardian consent and operational readiness remain outstanding.

See the [engineering walkthrough](phase-2-engineering-walkthrough.md), [architecture decisions](architecture-decisions.md), [API contracts](api-design.md) and [ERD](erd.md).

---


# Phase 1.2 acceptance report

December 15, 2026 · Asia/Kolkata

**Phase 1 isolated acceptance passed.** All 27 stages exited successfully, including project cleanup. No mandatory suite blockers remain. The final regression repeated all 117 backend cases, 26 frontend cases and six Chromium journeys with zero failures, skips or unexecuted cases. Lint, typecheck and production build also passed again. Repetitions are excluded from the distinct count.

Both npm audits reported zero known vulnerabilities. pip-audit found no known vulnerabilities in 70 audited distributions, including pip 26.3.1. It skipped the unpublished local campus-foundation package. All three audit commands completed.

## Isolated execution

Run `./scripts/test-acceptance.sh` from the repository root. It selects only `compose.test.yaml` and project `campus-acceptance`. The tests ran sequentially against PostgreSQL 17. The pytest fixture compared the engine URL with TEST_DATABASE_URL and checked the connected database name against the configured `campus_unit_test` before migration or cleanup. The live probe verified `campus_test` at Alembic head `0001`. Only the labeled acceptance volume was reset. Development storage and the original test.py were preserved.

| Category | Total | Passed | Failed | Skipped | Unexecuted | Findings and fixes |
|---|---:|---:|---:|---:|---:|---|
| Backend unit | 44 | 44 | 0 | 0 | 0 | Nullable and invalid password encodings rejected |
| Migration | 2 | 2 | 0 | 0 | 0 | Round trip, catalog, metadata and existing row preservation |
| Database | 4 | 4 | 0 | 0 | 0 | Schema, foreign keys, unique, NULL and check constraints |
| API | 16 | 16 | 0 | 0 | 0 | Passwordless login denial, cookie lifetime, institution and membership workflows |
| Security | 42 | 42 | 0 | 0 | 0 | Fixed both review decisions. Verified CSRF, session revocation, replay, role and tenant boundaries |
| Concurrency | 9 | 9 | 0 | 0 | 0 | Registration, refresh, logout, revocation and competing membership decisions |
| Frontend unit and component | 26 | 26 | 0 | 0 | 0 | Ten Vitest files |
| Chromium E2E | 6 | 6 | 0 | 0 | 0 | Four selector failures resolved. Real frontend, API, Mailpit and PostgreSQL |
| **Distinct test cases** | **149** | **149** | **0** | **0** | **0** | **117 backend, 26 frontend, 6 browser** |
| Frontend quality checks | 3 | 3 | 0 | 0 | 0 | ESLint, TypeScript and production webpack build with standalone packaging |
| Infrastructure stages | 8 | 8 | 0 | 0 | 0 | Corrected watcher image isolation |
| Dependency audits | 3 | 3 | 0 | 0 | 0 | npm full, npm production and pip-audit |

Infrastructure counts the eight runner stages from live-stack through hot-reload excluding browser. These cover clean startup and PostgreSQL health, network/readiness, sentinel creation, backend recreation and persistence, PostgreSQL recreation and persistence, and hot reload with runtime restoration. The backend startup command chains Alembic, guarded seeding and server startup. There is no separate migration container in this stack. The live probe checked DNS, health, readiness, frontend login, API proxy and Mailpit. Real inbox verification and password recovery demonstrated delivery.

## Failure analysis

| First observation | Classification | Evidence and resolution |
|---|---|---|
| 40 unit passes, one failure | Application bug | Argon2 attempted to encode NULL and raised AttributeError. Validate the stored encoding before parsing. |
| Review of the login fallback | Application bug found by inspection | A fixed dummy match could sign in an active passwordless user. Randomize the dummy and independently require a real hash after comparison. Both matching and nonmatching controls returned the same 401 as an unknown account, without session or identity changes. |
| Intermediate 43 passes and one failed token test | Incorrect test expectation introduced during editing | Removed a misplaced Argon2 prefix check from the random-token test. Retained it for hashes. |
| API 15/16 | Application contract bug | Max-Age existed, Expires was absent. Added matching absolute expiry and verified the parsed dates. |
| Security 40/42 | Application bug | Approval and rejection raised MissingGreenlet on updated_at. Flush and explicitly refresh the generated timestamp before serialization. New assertions compare the response with committed state. |
| First backend regression 114/117 | Same application failures | This pass reused the original test image and reproduced the cookie and two review failures. |
| E2E-02, 04, 06 | Test fixture problem | Ambiguous alert matched Next.js route announcements. Scope alerts to main. |
| E2E-01 | Test fixture problem | Exact label lookup found zero options. Use the accessible combobox role and name while preserving the two-option and approval assertions. |
| Watchers observed both changes but restoration failed | Environment configuration | Build tag replaced the runtime frontend. First browser regression could not start. A dedicated watcher image restored healthy runtime services. |
| pip-audit reported 12 entries | Dependency configuration | Six distinct advisory IDs affected pip 25.0.1. Pinned pip 26.3.1 in the shared backend base stage and rebuilt. |

Earlier Docker access and host DNS failures were environment blockers. The isolated run used Docker access and working registry connectivity. No test was classified as flaky. The four first-pass browser failures have masked screenshots and response traces in `.artifacts/failures/`. Traces record timing, method, route or resource type and status. Full Playwright archives can contain credentials, session cookies and email action tokens, so raw tracing was disabled. The E2E-01 screenshot covers the primary student page. The separate admin selector failure is recorded in the Playwright log.

## Coverage and evidence

Backend coverage measured 586/712 statements (82.30%) and 62/138 branches (44.93%), for 76.24% combined. Selected frontend coverage measured 87.78% statements, 75.19% branches, 82.14% functions and 100% lines. Frontend scope covers services, feature components and Protected. These measurements leave untested paths.

Ignored evidence is local to this checkout. See `.artifacts/initial/` for the original unit failure and fixed run, `.artifacts/first-full/` for the first stack attempt and `.artifacts/summary.json`, per-stage logs, JUnit XML and coverage files for the clean rerun. Category deselections reflect partitioning. Later runs replace those files. See the [case catalog](test-cases.md), [testing workbook](testing-lab.md) and [reproduction guide](test-strategy.md).

## Outstanding launch work

Live Google OAuth remains unverified. The local identity test does not contact Google. Production HTTPS cookie behavior, child safety and data protection, guardian consent, retention and deletion, operational security, edge rate limiting and backup restoration need separate production validation. The existing Unicode password policy differs between the frontend and backend outside the common ASCII cases. Phase 2 remains out of scope.
