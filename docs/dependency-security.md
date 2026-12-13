# Dependency security review — Phase 1.1

Historical findings; superseded remediation is recorded below and in [Phase 1.2 acceptance](acceptance-report.md).

The completed `npm audit --json` reported three package entries: one moderate and two critical. Installed versions below come from the committed lockfile, not inferred latest versions.

| Package | Installed | Audit severity | Exposure | Patch information / decision |
|---|---|---|---|---|
| `@vitest/mocker` | 3.2.7 | Moderate | Test tooling; dangerous if its development mock server is exposed | Audit marks redirect-mock traversal fixed at 4.1.11 and unauthenticated mock registration fixed at 4.1.12; upgrade compatible Vitest/mocker together |
| `tinypool` | 1.1.1 | Critical | Test worker pool; prototype-polluted worker options can lead to code execution | Patched boundary reported as 2.1.2; forcing a different major under Vitest 3 is not a safe compatibility assumption |
| `vitest` | 3.2.7 | Critical aggregate | Direct dev dependency with vulnerable mocker/worker graph | npm proposed Vitest 5.1.2, a major upgrade; did not apply `audit fix --force` |

Sources: [Vitest advisory](https://github.com/vitest-dev/vitest/security/advisories/GHSA-82fw-gwwq-j7x9), [mock registration advisory](https://github.com/advisories/GHSA-qxg6-89mg-rqv8), [worker-option advisory](https://github.com/tinylibs/tinypool/security/advisories/GHSA-85c8-ppgw-ccpr) and [tinypool releases](https://github.com/tinylibs/tinypool/releases). The audit reports multiple advisories per package; “three” refers to affected package entries, not exactly three underlying advisories.

A controlled `npm install --save-dev vitest@4.1.12` was attempted as a smaller migration step than 5.x. It failed on registry DNS resolution before a usable install. No untested major override or force-upgrade was committed. The package/lockfile still use Vitest 3.2.7. The next engineer must inspect the resolved dependency graph and patched transitive versions rather than assume this direct version alone fixes everything, then rerun unit tests, lint, typecheck, build and audit.

Vitest 4 is still a major compatibility change. Validate its Node/Vite requirements, JSDOM environment, mock factory isolation, `vi.hoisted`, worker options and test discovery against the repository's Node 22 Docker build and existing Vitest configuration. Do not independently override `@vitest/mocker` to a different major.

The earlier frontend image contained the entire development `node_modules` tree. The new multi-stage Dockerfile copies only the standalone runtime artifact into its final image, which is intended to keep these test packages out of runtime. This is packaging mitigation, not a patched test environment; the new image needs runtime validation. `npm audit --omit=dev` was attempted but failed DNS resolution, so there is no verified clean production audit result. Python dependencies also remain unpinned beyond version ranges; Python advisory review/lockfile generation needs registry access.

## Phase 1.2 remediation and current evidence

Controlled installation of vitest@4.1.12 and matching @vitest/coverage-v8@4.1.12 succeeded. Resolved @vitest/mocker is 4.1.12; no tinypool package remains in the lock graph. The installer printed zero vulnerabilities. All 26 frontend tests, type checking, lint and production build passed after the upgrade. Config moved to .mts/import.meta.url to retain ESM compatibility. No force-upgrade or incompatible transitive override was used.

The [maintainer's mock-registration advisory](https://github.com/vitest-dev/vitest/security/advisories/GHSA-qxg6-89mg-rqv8) identifies 4.1.12 as patched. The [tinypool advisory](https://github.com/tinylibs/tinypool/security/advisories/GHSA-85c8-ppgw-ccpr) identifies 2.1.2 as patched; this project instead removes that dependency through the supported Vitest upgrade. Historical audit severity was critical for the installed tinypool entry; individual maintainer advisories can use a different severity. Retain the original audit attribution rather than silently changing it.

Standalone npm audit and npm audit --omit=dev were rerun but failed registry DNS (ENOTFOUND). Therefore the install-time zero result is not labeled a later successful standalone audit. pip-audit could not start and uv sync failed fetching Python dependencies; no Python advisory result is invented. Reproduce with the commands in the current acceptance report. These packages are development dependencies; the production frontend artifact uses standalone runtime packaging. New Docker image/runtime verification remains blocked.
