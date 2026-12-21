# Development acceptance evidence

## Mac acceptance and preview • 22 December 2026, 01:00 IST

All 33 recorded acceptance stages passed, including regression, inventory, benchmark, audits, recovery and cleanup. The inventory records 334 backend, 61 frontend and 38 browser passes, 433 distinct cases including all 331 baseline cases. A separate preview run passed 12 of 13. The mobile test reached its gallery extension and failed during desktop combined search. Chromium can clear a search input on Escape when dismissing autocomplete. The updated handler prevents that default only while suggestions are displayed. The existing debounce test now checks both Escape behaviors. The gallery checks text retention and all three submitted filters before checking the first result.

After this edit all 61 component tests, type checking, lint and production build passed locally. The 13 preview journeys were collected only. The full green run predates this change. The final gallery and port 3410 remain unverified. Partial real captures exist under .artifacts/phase-3-preview/. Rebuild the preview with ./scripts/phase3-preview.sh.

## Mac run completed 22 December 2026 at 00:46 IST

Acceptance remains pending. All 433 tests passed on the first pass (334 backend, 61 frontend, 38 browser). The repeat passed 334 backend, 61 frontend and 37 browser journeys. Only browser-regression failed among 32 recorded stages. Recovery and cleanup passed. The final inventory stage and preview did not run. DISCOVERY-E2E-04 matched two Marathons links before the sports view settled. The revised test waits for each category heading and scopes the link to category navigation. Typecheck, lint and collection of all 38 journeys passed after the edit. Live rerun required.

## Completed Mac run • 22 December 2026, 00:36 IST

**Acceptance failed.** Cleanup and recovery finished. Counting repeat passes only once, 427 of 433 passed. Backend 331/334, frontend 61/61 and browser 35/38. All API, security, database, concurrency and storage cases passed. Dependency audits, infrastructure checks and benchmark passed. Final inventory comparison was gated on green stages and did not run.

Three migration cases reported schema drift for discovery_words. The actual reflected per-column expression groups the first two weighted vectors. Matching that grouping changed Alembic’s comparison from different to equal against both recorded PostgreSQL expressions. No migration changed. Discovery journeys 04 and 13 timed out locating Category. They now use the named combobox. E2E-05 received 429 after worker restarts repeated role logins. The setup now authenticates only the roles used in each worker. Limits remain enforced. These fixes postdate the Docker build. Native unit (152), component (61), lint, build and type checks passed. The 38 browser cases collected. Rebuild and rerun with ./scripts/test-acceptance.sh before preview.

All 33 top results met their judgments and the six persona checks passed. Precision@5 was 0.28485 with missing slots scored as misses. Recall@10, MRR and NDCG@10 were each 1.0 on this small catalog. See [performance evidence](discovery-performance.md). No new live preview or gallery was produced.

## Mac acceptance in progress • 22 December 2026, 00:20 IST

The latest Mac reports supersede the earlier partial run. Backend XML shows 324 passes and 10 failures across 334 cases. Database, storage, unit and concurrency passed. API passed 32/33, security 87/93 and migration 3/6. The browser stage started after live-stack passed. Its first failure trace reached the membership request (201). No final browser report was available at this checkpoint. Port 3410 was closed.

All six persona checks passed in test_personas. The 33-query run recorded Precision@5 0.28485, Recall@10 1.0, MRR 0.98485 and NDCG@10 0.98882. The diplomacy conference query ranked Ecology conference above Meridian MUN. These figures precede the scoring adjustment.

Changed the institution selector to send an ID, reserved 20 of the 30 text points for matching all prefixes, asserted the current session field, corrected a false heat-key match on Amphitheatre and placed child fixtures within their parent interval. The earlier offline index comparison used the full DDL. SQLAlchemy uses the pretty-printed per-column expression, so the metadata now uses a single line and the migration test records that expression for diagnosis. Live schema parity is unresolved. The runner now prints stage starts. After edits, 152 backend units, 61 frontend tests, lint, typecheck and build passed locally. Rerun the isolated suite once the current process exits. Do not start overlapping suites. No preview or acceptance claim.

## Phase 3 follow-up • 22 December 2026

**Acceptance pending.** The Mac run advanced past Docker preflight. Its report showed 152 backend unit passes, a green frontend stage, 3 of 6 migration tests passing and 8 of 9 database tests passing. The API XML contained zero cases. The separate preview reported one setup failure and twelve unexecuted journeys. Do not treat these as results from a completed run.

- The login sender opened a second BroadcastChannel object. The local provider could receive the account change and reload /login while routing to onboarding. The provider and API now share one channel. A new Vitest regression checks that a successful login leaves the current tab alone and the other tab receives the change, then checks the reverse direction.
- The database test still enumerated the 0008 tables. Its exact set now includes the four new tables. The PostgreSQL round-trip XML recorded 34 tables at 0008 and 38 at 0009 including tracking, twice each. The preservation checks passed before the final Alembic check failed.
- Comparing the recorded discovery_words expression with Alembic reproduced a difference in grouping, casts and line breaks. SQLAlchemy now renders matching metadata. The same offline comparison returned equal. No migration was edited. A fresh database run must confirm all three schema comparison failures are resolved.
- Local rerun after fixes passed 152 backend units and 61 frontend tests, lint, typecheck and build. Inventory is now 433. Docker socket access remains denied here. The full regression, browser redirect, evaluations and preview remain unverified after these fixes.

## Historical Phase 3 check • 17 December 2026

**Phase 3 remains unaccepted.** 212 of 432 distinct tests passed locally. The standalone acceptance command stopped at Docker preflight. No PostgreSQL or browser journeys ran.

### Regression comparison

| Category | Phase 2E | Added | Total | Passed | Failed | Skipped | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|---:|
| Backend unit | 104 | 48 | 152 | 152 | 0 | 0 | 0 |
| API | 27 | 6 | 33 | 0 | 0 | 0 | 33 |
| Concurrency | 31 | 3 | 34 | 0 | 0 | 0 | 34 |
| Database | 9 | 0 | 9 | 0 | 0 | 0 | 9 |
| Migration | 5 | 1 | 6 | 0 | 0 | 0 | 6 |
| Security | 75 | 18 | 93 | 0 | 0 | 0 | 93 |
| Storage | 7 | 0 | 7 | 0 | 0 | 0 | 7 |
| Frontend | 48 | 12 | 60 | 60 | 0 | 0 | 0 |
| Playwright | 25 | 13 | 38 | 0 | 0 | 0 | 38 |
| Total | 331 | 101 | 432 | 212 | 0 | 0 | 220 |

The initial 408 cases grew by eight unit and sixteen database-backed cases. Comparing name multisets from pytest collection (334), Vitest XML (60) and Playwright listing (38) against scripts/phase2e-inventory.json found zero missing baseline entries in every group. This establishes presence only. The old 35 successful stages remain historical. See `.artifacts/phase-3/recheck.HzslvC/inventory.json` and `.artifacts/phase-3/acceptance/summary.json`. Repeats count once.

### Implementation

The new backend package app/modules/discovery contains filters, relationship metadata, SQL retrieval, ranking, explanations and public and private routes. [API contracts](api-design.md) cover search, suggestions, approved institutions, nearby requests, saved events, interests, follows and reset. Categories, artist and genre catalog endpoints are reused. [Search](search-architecture.md) combines weighted full text, prefix queries, pg_trgm and a live approval-scoped relational projection. [Recommendations](recommendation-engine.md) use declared interests and follows, time, category diversity and seven-day thresholded saves.

Revision 0009 adds saved_events, user_interests, artist_followers and institution_followers, two partial GIN indexes and pg_trgm. Static Alembic inspection found a single 0009 head and SQLAlchemy metadata contains 37 application tables, up from 33. A migrated database should have 38 tables including tracking. This was not checked on a running server. Revisions 0001–0008 and test.py are unchanged.

The consumer homepage at / supports filters, collections, optional location and category URLs. New pages include /saved, /preferences and /institutions/[id]. Artist profiles link to related events and genres. Cards use the public media route and category artwork fallback. Account changes include role-aware navigation, authorized member names and roles, current session indication, clearer password errors, conditional verification fields and onboarding prompts. Host city approximates event city. Education filters describe the event layer only. Featured festivals use posters and publication recency.

### Environment and execution

- Both full attempts with `./scripts/test-acceptance.sh` exited 1. Compose isolation passed. Docker client 29.7.2 and Compose v5.3.1 resolved desktop-linux without overrides. The user-owned socket exists but access was denied, including container and volume inventory. The desktop control tool also denied Docker Desktop access. Engine health, live projects, port ownership, volume mapping and startup are unknown. The host reports 10 logical CPUs and 16 GiB RAM. Container allocations are unknown.
- The standalone configuration targets PostgreSQL 17, campus_phase3_unit_test and campus_phase3_test, with unique project resources for media and mail. Preview overlays validated. Native PostgreSQL 18.4 initialization failed at shmget with operation not permitted. Local listening sockets were also denied. No test process migrated or cleaned an existing service. No Mailpit, hot reload, storage, recovery or persistence check ran.
- Migration 0009 compiled offline in both directions with four creates, four drops and six new indexes on upgrade. The [round-trip test](../backend/tests/test_migrations.py) compares preserved data across revisions, including media metadata. Fresh installation, upgrade, digest comparison, downgrade, actual table inventory, extension and index presence, and schema parity all await PostgreSQL.
- Python collection originally failed on missing SMTP and image dependencies. Deferring imports until use allowed full collection. The repeated native run passed 145 unit cases on Python 3.14 and seven file tests with compatible Pillow on 3.12. The complete service still requires its declared dependencies. No new backend coverage was measured. The historical branch figure was 35.21%.
- Frontend lint, typecheck, production build and repeat Vitest passed. Configured branch coverage was 62.09% (688/1108). Registry DNS blocked npm audits and Python package retrieval. pip-audit was unavailable. These are unresolved checks.
- A supplemental in-process ASGI probe verified anonymous denials, invalid limits and query lengths, no-store headers and 404 responses on all 11 discovery operations under a simulated production setting. See guards.log in the recheck directory. The probe is outside the inventory. [Live security checks](discovery-security.md), especially age assurance, media and revocation, remain mandatory.

### Engineering findings and next evidence

The previous changes isolated cleanup, corrected database targeting, disambiguated description fields, fixed an effect-based lint error, updated the approval locator and suppressed excursion logistics. This pass corrected combined city and weekend parsing, added acronym and city spelling support and covered repeated category filters. The parser previously treated “this weekend” as part of the city. The stronger unit assertions passed. Actual ranking and database filter behavior remain unknown.

[Relevance](search-relevance.md) now includes 33 predeclared queries across 18 records alongside the earlier 19-query check. [Six personas](recommendation-engine.md) test personalization and cold start. Neither experiment ran. No precision, recall, MRR, NDCG, persona order, domain bias or live context result is available. [Performance](discovery-performance.md) defines eleven workloads at 1,000 and 10,000 events. Plans, latency, throughput, errors, SQL counts, CPU, memory and connection usage remain unmeasured. No query optimization is claimed.

After a successful isolated acceptance run, use `./scripts/phase3-preview.sh`. The configured address http://127.0.0.1:3410/ is unverified. The preview is not running from this session. No browser was available for a live walkthrough. No screenshots or gallery were produced. The intended output is `.artifacts/phase-3-preview/index.html`. [Lab 7](phase-3-engineering-walkthrough.md) describes test-only access and capture. Component tests exercised loading, empty and error states, filters, suggestions and account changes. Keyboard behavior, actual card layouts, role navigation, visual balance and mobile usability still require browser review. Branding was left unchanged. Production discovery remains disabled.

## Earlier milestones

| Milestone | Report | Evidence |
|---|---|---|
| Phase 2D | [Engineering hardening](phase-2d-acceptance.md) | 297 distinct passing cases, all 291 previous cases retained, 36 recorded stages including the stack resume check |
| Phase 2E | [Entertainment and event programs](phase-2e-acceptance.md) | [331 distinct passing cases](../scripts/phase2e-inventory.json) across 258 backend, 48 component and 25 browser tests. All 35 stages passed, including repeats and recovery. |

Scope remains local development. The GitHub-hosted workflow has not run. Production discovery is disabled. HTTPS, secure cookies, live Google OAuth, safeguarding, age verification and consent, moderation and malware scanning, storage, data lifecycle, incident response and disaster recovery remain separate release requirements.

## Historical acceptance evidence

# Phase 2C acceptance report

December 16, 2026 · Asia/Kolkata

**Phase 2C passed isolated development acceptance.** The final `./scripts/test-acceptance.sh` exited 0 with 30 successful stages. All 291 distinct cases passed. The [Phase 2B inventory](../scripts/phase2b-inventory.json) contained 231 cases, all retained. Each final repeat passed the same 229 backend, 43 component and 19 Chromium cases. Counts exclude repeated execution, category deselections, compilation and discovery.

| Category | Previous | Added | Total | Passed | Failed | Skipped | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|---:|
| Backend unit | 77 | 14 | 91 | 91 | 0 | 0 | 0 |
| Migration | 4 | 1 | 5 | 5 | 0 | 0 | 0 |
| Database constraints | 6 | 2 | 8 | 8 | 0 | 0 | 0 |
| API integration | 23 | 3 | 26 | 26 | 0 | 0 | 0 |
| Security | 58 | 9 | 67 | 67 | 0 | 0 | 0 |
| Concurrency | 17 | 10 | 27 | 27 | 0 | 0 | 0 |
| Storage integration | 0 | 5 | 5 | 5 | 0 | 0 | 0 |
| Vitest | 34 | 9 | 43 | 43 | 0 | 0 | 0 |
| Playwright Chromium | 12 | 7 | 19 | 19 | 0 | 0 | 0 |
| **Distinct tests** | 231 | 60 | 291 | 291 | 0 | 0 | 0 |

## Implementation and controls

- **Schema.** PostgreSQL inspection verified 21 application tables at 0003 and 27 at 0006, or 22 and 28 including alembic_version. [0004](../backend/alembic/versions/0004_agenda.py) added organizers and schedules. [0005](../backend/alembic/versions/0005_access.py) added eligibility, allowed institutions and invitations. [0006](../backend/alembic/versions/0006_media.py) added media metadata. The three revisions separate the backend stages. See the [physical design](database-design.md) and [ERD](erd.md) for indexes, checks and FKs. btree_gist is the only added extension.
- **Hierarchy and allocation.** Creation fixes the parent edge under host authorization. Recursive visibility excludes private or withdrawn ancestors. The partial GiST exclusion constraint rejects simultaneous exclusive reservations while allowing adjacent intervals. Cancellation releases the event's own reservations. Child statuses, history and independent reservations remain intact.
- **Permissions and review.** The service rechecks active host membership and per-event responsibilities. Only authorized administrators can assign. Operational grants and invitations leave the content version unchanged. Draft session, venue, eligibility, allowlist and media changes participate in renewed review. Ordered content, references and media checksums bind publication to a specific submission. Child approvals are independent. Changes to inherited policy take effect through the ancestor's review and visibility gate.
- **Connected UI.** Organizer and administrator previews link to /organizer/events/[id]/configure. The organizer list includes manageable institution events. Delegates find individual tasks on /organizer. The existing editor handles age and guardian fields. Public details include approved programs, child links and general restrictions. /invitation and /invited/[id] use authenticated acceptance and restricted viewing. See the [API contract](api-design.md) for route names and bodies.
- **Media.** The private local adapter serves validated images and attachment-only PDF brochures from a separate volume. Immutable server keys, bounded parsing, SHA-256 verification, rollback cleanup, deferred retirement and offline reconciliation cover storage failures. The [workbook](testing-lab.md#phase-2c-practice) documents recovery.
- **Eligibility and invitations.** Age uses each program's UTC start date. One active enrollment must satisfy restrictions across the hierarchy. Unresolved facts have reason codes. Invitations target an existing verified identity, store only a digest and expire even after acceptance. An invitation never confers eligibility.

## Execution and evidence

The initial isolated gates passed 14 hierarchy/assignment/agenda checks after a query fix, 12 eligibility/invitation/migration checks, and 20 storage/approval/migration checks after a cleanup fix. These subsets overlap the final suite. The original working tree already contained Phase 2B changes. SHA-256 verification matched test.py and migrations 0001, 0002 and 0003. The standalone project campus-acceptance used campus_unit_test and campus_test with separate test storage. Test project resources were recreated without targeting development volumes.

The runner verified a fresh schema, repeated upgrades, metadata consistency, downgrade and preservation of institutional data, event identity, approval identity and digest. The retained approval could publish after upgrade. Live readiness confirmed campus_test at head 0006. The actual frontend proxy, SMTP through Mailpit, backend and PostgreSQL recreation, committed sentinel, uploaded poster and brochure checksums, HTTP retrieval, hot reload of disposable source copies and runtime restoration passed. Both frontend passes ran lint, TypeScript, Vitest, production webpack build and packaging. Two additional time-zone runs each passed 17 event component checks.

Backend coverage recorded 1,575 of 2,011 statements and 166 of 438 branches, 71.09% combined. Frontend coverage in the configured scope recorded 69.53% statements, 61.33% branches, 59.04% functions and 69.13% lines. These figures leave untested paths. Passing acceptance does not establish exhaustive coverage.

Both npm audits reported zero known vulnerabilities. pip-audit reported no known vulnerabilities across 73 distributions. The unpublished local campus-foundation package was outside registry coverage. The audited image included Pillow 13.0.0, pypdf 7.4.0 and python-multipart 0.0.34.

The seven new browser scenarios used real services and independent account contexts. They covered child creation, a multi-day booking conflict with adjacent recovery, restricted assignments, student eligibility, reviewed poster and brochure delivery, authenticated recipient access via Mailpit, and withdrawal followed by renewed publication. [The catalog](test-cases.md) maps cases to code. Evidence lives in the ignored .artifacts directory. Inspect summary.json, backend-*.xml, frontend-first.xml, frontend.xml, browser-first.xml, browser.xml, phase2c-comparison.json and per-stage logs. The [comparison script](../scripts/compare-inventory.py) checks class/name multisets and refuses failed or skipped cases.

## Defects and corrections

| Classification and failing check | Cause and correction | Retest evidence |
|---|---|---|
| Application bug · test_schedule_boundaries_and_scope | A strict body integer rejected the textual version query with 422 before the nested ID check. A positive integer query parameter now permits parsing and reaches the ownership check. | A mismatched schedule returns 404. A valid delete persists. |
| Application bug · test_media_round_trip, test_failed_replacement and test_metadata_failure | Parsed Starlette FormData did not implement async context management. upload now closes it explicitly in finally after bounded reading. | The complete storage layer passed, including injected disk and database failures. |
| Test fixture issue · component suite | Four assertions used DOM matchers before their Vitest registration. The suite imports the installed matcher extension. | All configuration cases passed, including duplicate writes and preserved fields. |
| Test locator issues · CONFIG-02 and CONFIG-03 | A document-wide alert also matched the route announcer. A member select was ambiguous with its option text. Scope the alert to main and use an explicitly labelled combobox. | The first diagnostic browser run passed 15 of 19. Both final browser runs passed all 19. |
| Test environment and retry interaction · E2E-03 and E2E-05 | Worker restarts repeated fixture sign-ins. The E2E-05 trace confirmed 429. The other timeout occurred in the same login sequence without independent status evidence. Corrected the earlier selectors and reran a clean stack without relaxing rate limits. | Both session journeys passed twice. |
| Outdated test expectation · test_schema_inventory_and_column_contract | The first full run failed the exact 0003 inventory check. Added all six expected relations while preserving set equality, user-column and FK assertions. | All database checks and the inventory comparison passed on the final run. |

## Release boundaries

Production discovery and audience access stay closed. Live Google OAuth, HTTPS and secure cookies, child safety, verified guardian consent, moderation, malware scanning, isolated production object delivery, distributed rate limiting, operational security, backups and restore drills remain outstanding. Email delivery and SQL commit are separate operations. An interrupted transaction may leave an unusable link or orphan bytes. Validation does not establish malware safety. The program embeds the first 100 visible direct children. UI edits are section-based and should be saved before switching sections. Eligibility is advisory. No registration, ticketing, payment, competition engine, personalized recommendation or later milestone was started.

---

# Phase 2B acceptance report

December 16, 2026 · Asia/Kolkata

**Phase 2B passed isolated development acceptance.** The final `./scripts/test-acceptance.sh` exited 0. All 27 stages passed. Comparing JUnit case names against Phase 2A found zero missing tests. The repeat run passed the same 185 backend, 34 frontend and 12 browser cases. Lint, TypeScript, production build and packaging passed.

## Implementation

Phase 2B connects the organizer dashboard, event list, draft editor and preview, institutional queue and review, and public listing and detail. The seven versioned commands share the existing request transaction and event locking. Revision 0003 adds event_approval_requests, bringing the database to 21 application tables plus alembic_version. The original test.py and migrations 0001 and 0002 matched their recorded SHA-256 hashes. Only the isolated Compose project and its two dedicated test databases were used. Development storage was preserved.

| Layer | Retained | Added | Executed | Passed | Failed | Skipped | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|---:|
| Backend unit | 67 | 10 | 77 | 77 | 0 | 0 | 0 |
| Migration | 3 | 1 | 4 | 4 | 0 | 0 | 0 |
| Database constraints | 6 | 0 | 6 | 6 | 0 | 0 | 0 |
| API | 20 | 3 | 23 | 23 | 0 | 0 | 0 |
| Security | 47 | 11 | 58 | 58 | 0 | 0 | 0 |
| Concurrency | 10 | 7 | 17 | 17 | 0 | 0 | 0 |
| Vitest | 26 | 8 | 34 | 34 | 0 | 0 | 0 |
| Playwright Chromium | 6 | 6 | 12 | 12 | 0 | 0 | 0 |
| **Distinct cases** | **185** | **46** | **231** | **231** | **0** | **0** | **0** |

The original 185-case baseline contained 153 backend, 26 frontend and six Chromium cases. The current backend total alone is 185. Category deselections, repeats and the nine focused timezone and login-cache checks are excluded from the distinct total.

## Acceptance evidence

| Area | Observed result |
|---|---|
| Organizer | EVENT-01 created, edited and reloaded a persisted draft. The form test preserved unsaved text on 409. |
| Approval and publication | EVENT-02 used separate creator and reviewer contexts. EVENT-04 verified rejection, correction and two attempts. A changed approved version failed publication until reviewed again. |
| Discovery | EVENT-03 filtered by category and opened the published detail as a student. Public response checks excluded organizer IDs, private venue addresses and review remarks. |
| Isolation | EVENT-05 denied a foreign administrator access to a private event. API tests denied self-review and unauthorized commands and checked persisted state. |
| Cancellation and completion | EVENT-06 verified a previously visible detail and listing disappeared. API checks enforced completion authority and elapsed end time. |
| Transactions and races | A forced audit constraint failure rolled back the review and event. Seven lifecycle races produced one successful writer, one conflict and one additional audit. |
| Migration and infrastructure | Fresh migrations, 0001 data retention, 0002 draft and category retention, schema comparison and downgrade checks passed. The live probe confirmed campus_test at 0003. Backend and database recreation retained sentinel data. Proxy, Mailpit, hot reload and runtime restoration passed. |
| Dependency checks | Both npm audits found zero known vulnerabilities. pip-audit found no known vulnerabilities in 70 distributions. It skipped the unpublished local campus-foundation package. |

The initial review found the organizer preview was incorrectly using the reviewer-only flag. Removing that flag preserved the distinct reviewer route. The draft editor now offers explicit discard and reload after a version conflict. The cancellation test waits for successful rendering before asserting absence. The first Docker check found the daemon stopped. Starting Docker Desktop restored access. No suite controls or rate limits were relaxed.

Backend coverage tooling reported 1,071/1,338 statements and 107/282 branches, 72.72% combined. The selected frontend scope reported 73.45% statements, 64.38% branches, 68.25% functions and 73.02% lines. Browser journeys and coverage measurements have different scopes. The run does not prove exhaustive coverage.

## Reproduction and evidence locations

Run `./scripts/test-acceptance.sh` from the root. The runner uses project campus-acceptance with only compose.test.yaml and serial pytest execution. Local ignored evidence includes `.artifacts/summary.json`, category logs and XML, backend-regression.xml, frontend-first.xml, browser-first.xml, frontend.xml and browser.xml. The baseline is in `.artifacts/phase2a-baseline/`. The local comparison of case-name multisets is in `.artifacts/phase2b-comparison.json`. A future run replaces working reports. The [case catalog](test-cases.md), [walkthrough](phase-2-engineering-walkthrough.md), [testing workbook](testing-lab.md) and [API reference](api-design.md) describe the checks.

## Scope and release boundaries

The public API uses /api/v1/public/events and a slug plus UUID, preserving the original authenticated /events API. Discovery is limited to approved, published, top-level public events in development and test. Public details disappear after cancellation or withdrawal. Production discovery remains closed. Restricted audiences and child event discovery have no public access. The approval digest does not reconstruct past descriptions. Other browser sessions use navigation, focus or manual refresh to see changes.

Live Google OAuth, production HTTPS and browser cookie checks, child-safety review, guardian consent, retention and deletion, operational security and recovery validation remain outstanding. No participant registration, payments, tickets, media, invitation workflow, scheduling engine or recommendation service was added.

---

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
