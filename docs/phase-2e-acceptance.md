# Phase 2E · Entertainment and event programs

## Scope and evidence

Starting point was the [297-case Phase 2D inventory](../scripts/phase2d-inventory.json). The supplied Phase 2D and 2E conversation specification was used. No separate updated master-prompt attachment was accessible. The implementation covers the six additional non-entertainment program types named in the conversation.

The application remains one FastAPI service backed by PostgreSQL and one Next.js frontend. [Revision 0007](../backend/alembic/versions/0007_artists.py) creates artists, genres and artist_genres. It adds 21 genres and 19 children to the 17-category catalog. [Revision 0008](../backend/alembic/versions/0008_program.py) adds event_artists, stages and artist_performances, the schedule composite key and the event's validated program configuration. The resulting schema has 33 application tables and one Alembic table. SHA-256 checks match the original test.py and revisions 0001 through 0006.

Use /organizer/artists to submit profiles and portraits and /admin/artists to review them or manage genres. Use Lineup and program from an event preview and Manage sessions to set times. The reviewer opens the same versioned program from review. Public routes include /artists, /artists/[slug] and /events/[slug]. [The walkthrough](entertainment-engineering-walkthrough.md) links implementation code and test cases. See also [API contracts](api-design.md) and [database design](database-design.md).

## Defect and investigation log

| Case | Classification and evidence | Resolution and rerun |
|---|---|---|
| test_approval_migration_retains_draft | Fixture problem. The current ORM asked revision 0002 for a later server default. 37 passed and one failed. | Explicit historical insert returning only id. All 22 selected checks passed. |
| ENT-E2E-01 | Locator problem. Successful API responses preceded a timeout waiting for an exact wrapped label. Five remaining journeys were stopped. | Locate the named combobox. Journeys 01 and 02 passed in the next run. |
| ENT-E2E-03 | Navigation race. Switching browser contexts immediately after Back could capture the configuration URL. Three later cases were stopped. | Await the preview URL and navigate through the reviewer link. Journeys 03 through 06 passed in 10.7 seconds. |
| ENT-E2E-02 on repeat | Fixture collision. The first 25 journeys passed. The second pass reused Dance tent and Choir in the same institution. event_values derives the same slug and the unique institution/slug pair prevents another insert. | Include the random festival title in both child names. Preserve the database constraint and verify both links. |
| E2E-05 on repeat | Likely secondary rate limit. After the festival failure the replacement Playwright worker repeated five role logins. Four authentication, ten setup and seven session attempts put the last login at 21 against a 20-attempt window. The failure log showed the login URL, without a recorded HTTP status for this attempt. | Keep the limit and identity assertions unchanged. Correct the upstream fixture and rerun from a fresh isolated stack. |

The first full run stopped short of acceptance with 23 of 25 repeat journeys successful. Its application tests, infrastructure checks and dependency audits had passed. Only the subsequent clean run can establish the complete baseline.

A read-only source mount caused a Pytest cache warning during a focused check. No result depended on writing that cache. The standard Docker image includes source separately from the cached test tool installation. The browser and database suites use distinct isolated databases. To reproduce, run ./scripts/test-acceptance.sh at the root. The runner performs a fresh start and later repeats each test suite, then compares identities.

## Boundaries

This is development acceptance. Stages are event-scoped. Availability covers platform-managed sessions only. Profiles use one moderated portrait. Artist ownership claims and real-world identity checks remain manual. Event content uses frozen billing labels and links to independently reviewed profiles. Adult-only events stay outside anonymous discovery. Declared supervision and birth dates do not establish safeguarding or age assurance. No participant workflows, ticket sales, payments or Phase 3 recommendations were added.

Production discovery remains closed. HTTPS and secure cookies, live Google OAuth, child safety and age assurance, guardian consent, media rights and moderation, malware scanning, production object storage, retention and deletion, operational security, backups, recovery and incident response require separate validation.

## Database and infrastructure observations

An independent read on campus_test returned revision 0008, 34 public tables including the tracking table, 36 categories and 21 genres. Running the following during the isolated live-stack stage returned “No new upgrade operations detected.”

```sh
docker compose -p campus-acceptance -f compose.test.yaml exec -T backend alembic check
```

The sentinel probe fetched the verified portrait and both published event files through the frontend, compared them with private storage and rechecked the database sentinel after backend recreation and PostgreSQL recreation. The development watcher test used temporary source copies. No migration or data reset was run on the development database. A development stack still on 0006 will need its normal migration service before it can use the new schema.


## Final results

The clean isolated command exited successfully. All 35 recorded stages passed, including the independent repeat runs and identity comparison. All 297 baseline cases were retained. No repeated test is counted twice. The [new inventory](../scripts/phase2e-inventory.json) records all 331 identities. Chromium passed 25 of 25 in 37.4 seconds and again in 40.4 seconds on the retained data. The repeat backend run passed 258 of 258 in 44.97 seconds. Both component runs passed 48 of 48.

| Suite | Previous | Added | Total | Passed | Failed | Skipped | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|---:|
| backend-unit | 91 | 13 | 104 | 104 | 0 | 0 | 0 |
| backend-migration | 5 | 0 | 5 | 5 | 0 | 0 | 0 |
| backend-database | 8 | 1 | 9 | 9 | 0 | 0 | 0 |
| backend-api | 26 | 1 | 27 | 27 | 0 | 0 | 0 |
| backend-security | 71 | 4 | 75 | 75 | 0 | 0 | 0 |
| backend-concurrency | 27 | 4 | 31 | 31 | 0 | 0 | 0 |
| backend-storage | 6 | 1 | 7 | 7 | 0 | 0 | 0 |
| frontend | 44 | 4 | 48 | 48 | 0 | 0 | 0 |
| browser | 19 | 6 | 25 | 25 | 0 | 0 | 0 |
| **Total** | 297 | 34 | 331 | 331 | 0 | 0 | 0 |

Backend coverage measured 77.22% of statements and 35.21% of branches, 69.76% combined. Vitest's configured scope measured 68.09% statements, 61.65% branches, 55% functions and 68.15% lines. The expanded codebase has lower measured coverage than Phase 2D, particularly on backend branches. This leaves residual risk in less-traveled edit, removal and error paths.

The stack passed migration and schema checks, PostgreSQL and media persistence, proxy retrieval, Mailpit delivery, hot reload, build, type checking and lint. Both npm audits and the Python registry audit passed. The unpublished local project is outside registry coverage. Database stop, 503 response, restoration and readiness succeeded. GitHub-hosted CI remains unexecuted.

### Local performance evidence

| Concurrent workers | Requests | Requests/s | p50 ms | p95 ms | p99 ms | Errors | CPU cores | Memory start/end MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 280 | 268.3 | 3.33 | 5.83 | 7.11 | 0 | 0.72 | 158 / 160 |
| 4 | 280 | 466.1 | 7.7 | 11.49 | 48.5 | 0 | 1.2 | 160 / 162 |
| 8 | 280 | 411.9 | 17.48 | 37.58 | 47.39 | 0 | 1.27 | 162 / 164 |

There were zero unexpected HTTP or transport failures. The following per-path numbers are milliseconds at eight workers.

| Read | p50 | p95 | p99 |
|---|---:|---:|---:|
| listing | 15.42 | 30.23 | 44.51 |
| detail | 14.34 | 24.6 | 28.76 |
| category | 16.58 | 23.01 | 35.42 |
| children | 20.12 | 39.34 | 50.55 |
| sessions | 17.09 | 39.37 | 65.75 |
| dashboard | 19.37 | 28.4 | 38.08 |
| media | 18.69 | 38.17 | 47.39 |

The captured listing and category hydration statements took 1.585 ms and 0.035 ms respectively. These results apply to this local mixed read workload only.
