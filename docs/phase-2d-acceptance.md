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
