# Phase 2D · Engineering hardening

## Starting evidence and scope

The saved [Phase 2C inventory](../scripts/phase2c-inventory.json) contains 229 Pytest, 43 Vitest and 19 Chromium cases. The preceding 30-stage run passed. The source tree already included uncommitted Phase 2B and 2C work. SHA-256 checks covered test.py and the six accepted migrations. This milestone changes no schema and uses only the isolated campus-acceptance project. No development volumes are mounted by compose.test.yaml.

## What we investigated

The prior coverage report showed 38 unvisited branch arcs in lifecycle.py, 40 in participation.py, 32 in agenda.py, eight in media.py and 29 in the authentication router. An arc is a control-flow edge. A missing arc does not alone prove a vulnerability. Existing tests already race refresh, logout, membership decisions, event revisions and overlapping venue bookings. Additional cases target transitions between modules where each individual operation could be correct and the combination unsafe.

| Trust boundary | Code and exercise | Required observation |
|---|---|---|
| Verified session to invitation | [test_suspended_session_cannot_redeem](../backend/tests/test_hardening.py), current and verified in dependencies/auth.py | Suspension after login blocks redemption and accepted_at stays null |
| Child invitation through a revised parent | test_parent_withdrawal_blocks_valid_invitation and participation.lineage | A formerly valid child link produces 404 without consuming the invitation |
| Administrator changing a referenced venue | test_venue_change_cannot_shrink_active_session and service.change_venue | An undersized replacement conflicts. The stored agenda and version are intact |
| SMTP after metadata flush | test_smtp_rollback_and_retry and participation.issue | 503 contains no transport detail. Both audit and invitation roll back. Retry succeeds |
| Reviewed bytes and replacement | [test_missing_approved_bytes_block_publication](../backend/tests/test_storage.py), lifecycle.fingerprint, storage.Local.read | No publication if approved bytes are absent. Restore the original, publish, withdraw and replace. The old approval cannot publish the new bytes |
| Network interrupted during editing | [configure.test.tsx](../frontend/src/features/events/configure.test.tsx) and configure.Panel | The local session title remains editable after a failed mutation |

**Confirmed application defect.** Before the change, fingerprint hashed the committed checksum without opening the referenced object. The first targeted run produced four passes and one failure. Publication returned 200 after deleting the approved poster. The event row lock already serialized replacement. Inside that boundary the fix now reads and checks each stored object at submission and publication using a thread pool. An I/O or checksum error returns a generic 503. Recovery restores the same key and bytes and retries the same version. The extra I/O is bounded by the media quota. Files can still fail after commit, so downloads retain independent integrity checks.

**Review boundaries.** Managed queries apply host scope before pagination. Nested writes check item ownership. Delegation is narrower than creator access. Explicit command schemas reject status injection. CSRF and revoked-session checks run on protected mutations. The existing positive and denial cases cover foreign administrators, student privilege changes, inactive assignments, stale approval reuse, private children and file reads. Existing login and logout paths clear the TanStack Query client. The tests exercise account switching in a browser and the scoped cache in Vitest. Token submissions stay in POST bodies and invitation links use fragments. SQLAlchemy now hides bind parameters in diagnostic errors. Middleware and access logs must remain configured to avoid request-body capture. Production discovery is still disabled.

## Recovery and continuous integration

The [runner](../scripts/run-acceptance.py) deliberately stops only the test PostgreSQL service after browser regression, verifies a sanitized 503 from readiness, restores PostgreSQL in finally and probes real connections again. Privileged infrastructure checks reject non-test environments. The file tests include ordinary rollback, orphan detection, missing storage and preservation of prior bytes. The [reconciliation utility](../backend/scripts/reconcile_media.py) is for inspection and offline cleanup. No automatic destructive cleanup is performed on the development filesystem.

No GitHub Actions configuration was present. [The workflow](../.github/workflows/acceptance.yml) runs the same serial suite on pushes, pull requests and manual dispatch with read-only repository permissions, no deployment step and no persisted checkout credential. YAML parsing and the underlying suite were checked locally. No hosted runner was invoked. Hosted hardware, runner permissions and registry availability remain unverified.

## Reproduction

Run from the repository root, with one acceptance invocation at a time.

```sh
./scripts/test-acceptance.sh
python3 scripts/compare-inventory.py
```

The full command writes sanitized logs, JUnit files, summary.json, benchmark.json and listing-plan.txt in .artifacts. The baseline used by the comparison advances at each accepted milestone. Case names are compared as multisets. A repeat pass never adds to distinct totals.

## Performance laboratory

[benchmark.py](../backend/scripts/benchmark.py) verifies APP_ENV=test, a guarded URL and current_database() = campus_test. After the browser journeys it adds 600 synthetic read-model events, one in five private, nine child edges, 300 category links and 2,400 sessions. Synthetic review rows describe already-published read fixtures only. The actual submit/approve/publish path is exercised separately by integration tests and real browsers. A real authenticated user warms up all seven endpoints. An asyncio/HTTPX client runs 280 mixed reads at each concurrency, 40 per endpoint. Each worker waits for its own response. Percentiles use nearest rank and include request and response transfer. At 40 samples per endpoint the p99 is simply the slowest request.

The developer machine exposed ten CPUs to the Linux container. Its cgroup reported no explicit per-container CPU or memory cap. CPU is consumed core-seconds divided by elapsed seconds. Memory is cgroup usage at the beginning and end, not peak RSS. The measured container includes the client and FastAPI process. PostgreSQL runs separately. Requests use internal HTTP without network distance, TLS, CDN, browser rendering or external SMTP. This is a short local diagnostic and supplies no production capacity guarantee.

During recovery the captured category page used two SQL statements. The first involved a recursive union of 485 visible event IDs and a top-N heapsort using 48 KiB. PostgreSQL chose an events sequential scan because most rows passed and used the unique event/version index for review probes. The planner estimated only 11 rows for the union. The first query took 1.260 ms to execute and 1.623 ms to plan. The second fetched category labels for the page together in 0.032 ms of execution. Inner index loops in EXPLAIN are server operations, distinct from issuing SQL once per result in Python. Inspect the retained listing-plan.txt for the measured run's exact estimates. The experiment uses EXPLAIN and EXPLAIN (ANALYZE, BUFFERS) on the actual SQLAlchemy read statements.

The dashboard request measures a 100-row page. The current client fetches every page for exact totals. Wide page responses and serial pagination can cost more than rendering a single public page. The visible-root traversal evaluates the hierarchy even on detail lookups. Authenticated program reads walk ancestors and load eligibility per layer, so deeply nested trees need more round trips. The membership endpoint also fetches roles per membership. Those are candidates for a projected count endpoint, batch reads and a dedicated ancestor lookup if usage warrants them. The small, low-selectivity scans do not justify adding another index. Compare performance at realistic depth and look for pool wait time before changing connection limits. The observed throughput plateau alone cannot diagnose pool exhaustion.

An earlier run lost the Docker socket during the repeat Pytest pass. The container process reported unexpected EOF and subsequent Docker operations could not connect. The incomplete run was discarded. After Docker Desktop restarted, the test stack was restored, readiness returned a generic 503 with PostgreSQL stopped, and the full isolated command was restarted. This interruption was an environment failure.

The fresh run later encountered a server restart between Chromium execution and evidence recording. The browser log reported 19 passes in 23.3 seconds. All 19 JUnit records were checked for failures, errors and skips. Cleanup had stopped the stack. The remaining stages resumed from the saved summary with the same runner commands and named volumes. The additional resume-stack check records the restart. The repeat runs actually execute the complete suites again.


## Final results

The clean isolated command exited successfully. All 36 recorded stages passed, including the independent repeat runs and identity comparison. All 291 baseline cases were retained. No repeated test is counted twice.

| Suite | Previous | Added | Total | Passed | Failed | Skipped | Unexecuted |
|---|---:|---:|---:|---:|---:|---:|---:|
| backend-unit | 91 | 0 | 91 | 91 | 0 | 0 | 0 |
| backend-migration | 5 | 0 | 5 | 5 | 0 | 0 | 0 |
| backend-database | 8 | 0 | 8 | 8 | 0 | 0 | 0 |
| backend-api | 26 | 0 | 26 | 26 | 0 | 0 | 0 |
| backend-security | 67 | 4 | 71 | 71 | 0 | 0 | 0 |
| backend-concurrency | 27 | 0 | 27 | 27 | 0 | 0 | 0 |
| backend-storage | 5 | 1 | 6 | 6 | 0 | 0 | 0 |
| frontend | 43 | 1 | 44 | 44 | 0 | 0 | 0 |
| browser | 19 | 0 | 19 | 19 | 0 | 0 | 0 |
| **Total** | 291 | 6 | 297 | 297 | 0 | 0 | 0 |

Backend coverage measured 78.68% of statements and 38.01% of branches, 71.39% combined. Vitest's configured scope measured 69.93% statements, 62.7% branches, 59.04% functions and 69.64% lines. These measures do not imply that all risks were exercised.

The stack passed migration and schema checks, PostgreSQL and media persistence, proxy retrieval, Mailpit delivery, hot reload, build, type checking and lint. Both npm audits and the Python registry audit passed. The unpublished local project is outside registry coverage. Database stop, 503 response, restoration and readiness succeeded. GitHub-hosted CI remains unexecuted.

### Local performance evidence

| Concurrent workers | Requests | Requests/s | p50 ms | p95 ms | p99 ms | Errors | CPU cores | Memory start/end MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 280 | 281.5 | 3.13 | 5.46 | 6.38 | 0 | 0.71 | 152 / 154 |
| 4 | 280 | 431.9 | 8.12 | 14.33 | 30.31 | 0 | 1.18 | 154 / 156 |
| 8 | 280 | 423.6 | 15.79 | 39.35 | 44.14 | 0 | 1.23 | 156 / 158 |

There were zero unexpected HTTP or transport failures. The following per-path numbers are milliseconds at eight workers.

| Read | p50 | p95 | p99 |
|---|---:|---:|---:|
| listing | 14.4 | 28.68 | 39.02 |
| detail | 13.27 | 21.68 | 44.14 |
| category | 15.64 | 32.71 | 40.28 |
| children | 18.64 | 40.05 | 42.79 |
| sessions | 15.5 | 36.37 | 58.89 |
| dashboard | 17.65 | 29.43 | 41.2 |
| media | 16.31 | 41.2 | 44.05 |

The captured listing and category hydration statements took 1.451 ms and 0.033 ms respectively. These results apply to this local mixed read workload only.
