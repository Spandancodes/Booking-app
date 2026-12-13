# Phase 1.2 final acceptance report

Date: 2026-12-14, Asia/Kolkata. **Phase 1 is NOT accepted yet.** Backend/PostgreSQL, real browser and container infrastructure assertions have not executed in this session. No Phase 2 feature was added.

## Results at a glance

- Frontend: **26 tests passed, 0 failed, 0 skipped**, in 10 files on Vitest 4.1.12. All six original frontend tests were retained.
- Frontend lint, TypeScript, production webpack build and standalone asset packaging: **passed** after the controlled dependency upgrade.
- Playwright: **6 journeys discovered, not executed**. Discovery is not acceptance.
- Python syntax compilation, shell syntax, test Compose validation and diff whitespace checks: **passed**. Python compilation is not import/runtime verification.
- Backend unit invocation: **blocked**, `No module named pytest`. `uv sync` failed resolving PyPI packages including httpx/pytest-cov.
- Full acceptance: **blocked at Docker preflight**, permission denied on `/Users/spandansmac/.docker/run/docker.sock`. No test containers were started by that run.
- Negative control: **passed**. Removing the single-flight guard from a disposable API-client copy made exactly its coordination test fail; the real application source hash stayed unchanged. This intentional mutant failure is not a failed product test.
- Dependency remediation: controlled upgrade to Vitest and matching coverage plugin **4.1.12** succeeded; mocker is 4.1.12 and tinypool is absent from the resolved lock graph. The install command reported **0 vulnerabilities**. Subsequent standalone full and production audits were **blocked by ENOTFOUND**; there is no claim of a fresh standalone clean audit.
- Python audit: **blocked**, pip_audit unavailable and dependency installation DNS failed.
- Development data/volumes were not removed or used by destructive tests. Original test.py hash matches HEAD: **True**.

## Coverage results and interpretation

| Selected frontend scope | Measured result |
|---|---|
| Statements | 87.78% (115/131) |
| Branches | 75.19% (97/129) |
| Functions | 82.14% (46/56) |
| Lines | 100% (49/49) |

Scope: services, feature components and Protected. App pages/framework internals are excluded. Existing one-line components compress many branches into one line; **100% line coverage is not complete behavioral coverage**. Critical remaining gaps are all unexecuted backend/concurrency/browser assertions, production HTTPS behavior and live OAuth. Backend coverage is **not measured**, not 0%. No arbitrary threshold was used.

## Executed command evidence

Local generated evidence is ignored under .artifacts; this committed report records the observed run. The command logs can be regenerated using `python3 scripts/record-validation.py`.

| Check | Result | Exit code | Evidence |
|---|---|---|---|
| backend-unit | blocked | 1 | `.artifacts/backend-unit.log` |
| frontend-lint | passed | 0 | `.artifacts/frontend-lint.log` |
| frontend-typecheck | passed | 0 | `.artifacts/frontend-typecheck.log` |
| frontend-unit | passed | 0 | `.artifacts/frontend-unit.log` |
| compose-test-config | passed | 0 | `.artifacts/compose-test-config.log` |
| python-syntax | passed | 0 | `.artifacts/python-syntax.log` |
| shell-syntax | passed | 0 | `.artifacts/shell-syntax.log` |
| frontend-build | passed | 0 | `.artifacts/frontend-build.log` |
| playwright-discovery | passed | 0 | `.artifacts/playwright-discovery.log` |
| python-audit | blocked | 1 | `.artifacts/python-audit.log` |
| npm-audit | blocked | 1 | `.artifacts/npm-audit.log` |
| npm-production-audit | blocked | 1 | `.artifacts/npm-production-audit.log` |
| negative-control | passed | 0 | `.artifacts/negative-control.log` |
| diff-check | passed | 0 | `.artifacts/diff-check.log` |

The acceptance command `./scripts/test-acceptance.sh` returned 1, with `.artifacts/summary.json` marking Docker preflight blocked. It did not run destructive cleanup. Explicit backend/browser runs must occur after Docker becomes available. No mandatory test was silently skipped; backend/browser assertions were never reached.

## Per-test evidence table

Backend entries below are source test functions. Parametrization adds variants when collected; do not add their function count to the executed frontend count. Source nodeids are also written into JUnit by the fixture hook.

| Test ID | Feature | Engineering risk | Test type | Framework | Result | Evidence | Remaining issue |
|---|---|---|---|---|---|---|---|
| `test_invalid_inputs_and_anonymous_access` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_verification_single_use_and_privacy` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_forgot_password_generic_and_reset_revokes_sessions` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_password_change_revokes_all_sessions` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_expired_access_and_refresh` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_concurrent_refresh_is_strict_reuse_detection` | test_acceptance.py | Database/authorization/session invariant | Concurrency | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_logout_revokes_family_and_clears_cookies` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_session_owner_and_revocation` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_csrf_protection` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_rate_limit_and_generic_credentials` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_production_cookie_attributes` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_suspended_user_cannot_use_existing_session` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_expired_verification_and_reset_links` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_google_disabled_without_credentials` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_migration_roundtrip_and_metadata` | test_acceptance.py | Database/authorization/session invariant | Migration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_smtp_failure_rolls_back_and_redacts_errors` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_registration_and_reset_rate_limits` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_invalid_access_signature` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_google_state_rejected_before_external_exchange` | test_acceptance.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_revocation_serializes_with_concurrent_refresh` | test_acceptance.py | Database/authorization/session invariant | Concurrency | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_acceptance.py](../backend/tests/test_acceptance.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_registration_storage_and_redacted_response` | test_api_contracts.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_api_contracts.py](../backend/tests/test_api_contracts.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_required_registration_fields_leave_database_unchanged` | test_api_contracts.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_api_contracts.py](../backend/tests/test_api_contracts.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_rejected_csrf_does_not_mutate_profile` | test_api_contracts.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_api_contracts.py](../backend/tests/test_api_contracts.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_cookie_lifetime_and_scope` | test_api_contracts.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_api_contracts.py](../backend/tests/test_api_contracts.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_unknown_refresh_is_rejected_without_creation` | test_api_contracts.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_api_contracts.py](../backend/tests/test_api_contracts.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_signed_malformed_session_claim_returns_401` | test_api_contracts.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_api_contracts.py](../backend/tests/test_api_contracts.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_not_null_and_controlled_values` | test_constraints.py | Database/authorization/session invariant | Database | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_constraints.py](../backend/tests/test_constraints.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_email_unique_constraint` | test_constraints.py | Database/authorization/session invariant | Database | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_constraints.py](../backend/tests/test_constraints.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_foreign_key_and_composite_constraints` | test_constraints.py | Database/authorization/session invariant | Database | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_constraints.py](../backend/tests/test_constraints.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_schema_inventory_and_column_contract` | test_constraints.py | Database/authorization/session invariant | Database | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_constraints.py](../backend/tests/test_constraints.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_permission_decision_table` | test_decisions.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_decisions.py](../backend/tests/test_decisions.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_inactive_membership_cannot_supply_permissions` | test_decisions.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_decisions.py](../backend/tests/test_decisions.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_multiple_tenant_roles_do_not_leak_authority` | test_decisions.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_decisions.py](../backend/tests/test_decisions.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_concurrent_membership_decisions_are_atomic` | test_decisions.py | Database/authorization/session invariant | Concurrency | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_decisions.py](../backend/tests/test_decisions.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_duplicate_membership_and_audit_invariants` | test_decisions.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_decisions.py](../backend/tests/test_decisions.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_invalid_membership_state_transitions` | test_decisions.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_decisions.py](../backend/tests/test_decisions.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_cross_institution_role_assignment_has_no_side_effects` | test_decisions.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_decisions.py](../backend/tests/test_decisions.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_registration_login_rotation_and_reuse` | test_integration.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_integration.py](../backend/tests/test_integration.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_verification_reset_and_deactivation` | test_integration.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_integration.py](../backend/tests/test_integration.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_permission_boundaries` | test_integration.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_integration.py](../backend/tests/test_integration.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_membership_requests_approval_multiple_roles_and_institutions` | test_integration.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_integration.py](../backend/tests/test_integration.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_repeated_migration_preserves_existing_data` | test_migrations.py | Database/authorization/session invariant | Migration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_migrations.py](../backend/tests/test_migrations.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_concurrent_registration_invariants` | test_races.py | Database/authorization/session invariant | Concurrency | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_races.py](../backend/tests/test_races.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_replay_does_not_revoke_unrelated_families` | test_sessions.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_sessions.py](../backend/tests/test_sessions.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_selective_revocation_preserves_current_session` | test_sessions.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_sessions.py](../backend/tests/test_sessions.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_cross_institution_mutations_and_membership_rejection` | test_tenancy.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_tenancy.py](../backend/tests/test_tenancy.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_revoked_admin_membership_loses_permission_immediately` | test_tenancy.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_tenancy.py](../backend/tests/test_tenancy.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_institution_verification_and_privileged_role_scope` | test_tenancy.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_tenancy.py](../backend/tests/test_tenancy.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_institution_verification_rejection` | test_tenancy.py | Database/authorization/session invariant | API integration | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/test_tenancy.py](../backend/tests/test_tenancy.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_test_environment_rejects_development_database` | test_config.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_config.py](../backend/tests/unit/test_config.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_invalid_configuration_does_not_display_credentials` | test_config.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_config.py](../backend/tests/unit/test_config.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_database_guard_rejects_unsafe_targets` | test_config.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_config.py](../backend/tests/unit/test_config.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_production_rejects_placeholder_secrets` | test_config.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_config.py](../backend/tests/unit/test_config.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_password_salts_and_plaintext_exclusion` | test_crypto_policy.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_crypto_policy.py](../backend/tests/unit/test_crypto_policy.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_malformed_password_hash_fails_closed` | test_crypto_policy.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_crypto_policy.py](../backend/tests/unit/test_crypto_policy.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_password_length_boundaries` | test_crypto_policy.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_crypto_policy.py](../backend/tests/unit/test_crypto_policy.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_password_equivalence_partitions` | test_crypto_policy.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_crypto_policy.py](../backend/tests/unit/test_crypto_policy.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_graduation_year_boundaries` | test_crypto_policy.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_crypto_policy.py](../backend/tests/unit/test_crypto_policy.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_random_tokens_have_stable_nonplaintext_digests` | test_crypto_policy.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_crypto_policy.py](../backend/tests/unit/test_crypto_policy.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_generated_access_token_claims` | test_jwt.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_jwt.py](../backend/tests/unit/test_jwt.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_expired_token_rejected` | test_jwt.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_jwt.py](../backend/tests/unit/test_jwt.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_invalid_signature_rejected` | test_jwt.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_jwt.py](../backend/tests/unit/test_jwt.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_payload_tampering_rejected` | test_jwt.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_jwt.py](../backend/tests/unit/test_jwt.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_required_claims_rejected` | test_jwt.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_jwt.py](../backend/tests/unit/test_jwt.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_malformed_claims_rejected_safely` | test_jwt.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_jwt.py](../backend/tests/unit/test_jwt.py) | Install dependencies; enable isolated PostgreSQL execution |
| `test_public_registration_cannot_accept_role_fields` | test_security.py | Input/credential validation | Unit | Pytest / HTTPX / PostgreSQL as applicable | **Blocked; authored** | [backend/tests/unit/test_security.py](../backend/tests/unit/test_security.py) | Install dependencies; enable isolated PostgreSQL execution |
| FE-01 | withholds protected content when authentication fails | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/components/protected.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-02 | coordinates concurrent expired requests into one refresh | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/services/api.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-03 | does not echo HTML proxy failures or retry indefinitely | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/services/api.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-04 | sends same-origin credentials and the current CSRF header | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/services/api.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-05 | propagates failed refresh without an infinite retry loop | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/services/api.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-06 | retries a private request only once even if refresh succeeds | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/services/api.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-07 | reuses a rotation completed by another tab while waiting for a lock | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/services/api.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-08 | rejects invalid registration before sending a request | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/form.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-09 | clears previous-user private data before navigating after login | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/login-cache.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-10 | submits valid registration data and displays the generic success | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/workflows.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-11 | disables submission while the same request is pending | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/workflows.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-12 | renders failure feedback: Invalid email or password | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/workflows.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-13 | renders failure feedback: Check the submitted fields | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/workflows.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-14 | renders failure feedback: Network unavailable | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/workflows.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-15 | rejects a registration password [REDACTED] length 11 | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/workflows.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-16 | rejects a registration password [REDACTED] length 129 | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/workflows.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-17 | accepts a registration password [REDACTED] the 12-character boundary | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/workflows.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-18 | accepts a registration password [REDACTED] the 128-character boundary | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/auth/workflows.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-19 | targets the selected membership and refreshes its state after approval | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/institutions/admin.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-20 | renders platform denial without private review rows | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/institutions/admin.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-21 | blocks academic submission with no education level | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/institutions/browser.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-22 | displays an empty membership state | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/institutions/browser.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-23 | requires a valid name and slug before requesting platform review | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/institutions/register.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-24 | submits institution details for review without granting an administrative role | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/institutions/register.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-25 | saves edited profile through the API | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/users/profile.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| FE-26 | clears application-managed private caches when logging out | UI/network/private-state regression | Unit/component | Vitest + RTL | **Passed** | `src/features/users/security.test.tsx`; `.artifacts/frontend.xml` | Does not prove backend/browser behavior |
| E2E-01 | Onboarding and membership approval | Cross-service/browser integration | E2E | Playwright | **Blocked; discovered** | `frontend/e2e/*.spec.ts`; discovery log | Docker/browser stack execution |
| E2E-02 | Password recovery | Cross-service/browser integration | E2E | Playwright | **Blocked; discovered** | `frontend/e2e/*.spec.ts`; discovery log | Docker/browser stack execution |
| E2E-03 | Selective session revocation | Cross-service/browser integration | E2E | Playwright | **Blocked; discovered** | `frontend/e2e/*.spec.ts`; discovery log | Docker/browser stack execution |
| E2E-04 | Unauthorized navigation and browser origin | Cross-service/browser integration | E2E | Playwright | **Blocked; discovered** | `frontend/e2e/*.spec.ts`; discovery log | Docker/browser stack execution |
| E2E-05 | User switching and cookie isolation | Cross-service/browser integration | E2E | Playwright | **Blocked; discovered** | `frontend/e2e/*.spec.ts`; discovery log | Docker/browser stack execution |
| E2E-06 | Failed authentication | Cross-service/browser integration | E2E | Playwright | **Blocked; discovered** | `frontend/e2e/*.spec.ts`; discovery log | Docker/browser stack execution |
| INF-01 | Fresh startup / migrations / readiness / internal DNS / proxy | Availability / persistence | Infrastructure | Compose / Python probes | **Blocked; authored** | `scripts/run-acceptance.py` and probe scripts | Docker permissions |
| INF-02 | Backend recreation preserves sentinel | Availability / persistence | Infrastructure | Compose / Python probes | **Blocked; authored** | `scripts/run-acceptance.py` and probe scripts | Docker permissions |
| INF-03 | PostgreSQL recreation preserves sentinel | Availability / persistence | Infrastructure | Compose / Python probes | **Blocked; authored** | `scripts/run-acceptance.py` and probe scripts | Docker permissions |
| INF-04 | Disposable-source backend/frontend hot reload | Availability / persistence | Infrastructure | Compose / Python probes | **Blocked; authored** | `scripts/run-acceptance.py` and probe scripts | Docker permissions |
| REGRESSION-01 | Remove refresh coordination in temporary copy | Undetected duplicate refresh | Negative control | Vitest + Python | **Passed experiment** | `.artifacts/regression-demo.json` | No production safeguard was removed |
| AUD-01 | Full npm audit | Supply chain | Audit | npm | **Standalone blocked** | npm-audit.log; upgrade install reported zero | Registry DNS; repeat standalone audit |
| AUD-02 | Production npm audit | Runtime supply chain | Audit | npm | **Blocked** | npm-production-audit.log | Registry DNS |
| AUD-03 | Python package audit | Runtime/test dependencies | Audit | pip-audit | **Blocked** | python-audit.log | Missing tool / PyPI DNS |

## Bugs and engineering improvements

- Configuration validation now hides input dictionaries to prevent startup errors from echoing credentials; test-database guard failures are converted to structured validation errors. Tests are authored but backend execution remains blocked.
- Static inspection found that UUID construction on a signed list/dict session claim could escape as AttributeError/500. Added shared decode_access type/UUID validation, used by the real dependency. Pure JWT and HTTP regression tests are authored; backend runtime verification remains blocked.
- Unit tests no longer require database initialization. Database fixtures validate the actual engine/database, retain migration catalogs, migrate once, clean business records per test and restore migration head after destructive cases.
- Registration and refresh races now synchronize at real database boundaries, with independent request sessions and deadlines. PostgreSQL-only test connections have bounded statement/lock waits. No uniqueness constraint or security policy was weakened.
- Added tenant decision tables with positive controls and unchanged role/audit assertions; added one-winner membership-decision and terminal-state tests.
- Added accessible session-row labels for deterministic browser selection. No session API or authority was added.
- Added frontend pending/error/boundary, academic validation, institution-review, cache and API retry tests. Renamed Vitest config to .mts and used import.meta.url to avoid its ESM/CommonJS warning. Coverage artifacts are excluded from lint/Docker context.
- Added isolated named storage only to the browser test PostgreSQL service, label-checked fresh-run cleanup, readiness health checks, persistence sentinel and watcher experiments. Never merged development Compose into tests.
- The root acceptance script now records ordered stages and nonzero exits, with independent local validation and sanitized logs. Test-only package tooling is installed only in the testing image.

## Retained / new / consolidated

Retained original API and tenancy flows, all six frontend cases and original test.py. Expanded existing tests in place for concurrent refresh and SMTP rollback. Consolidated original basic Argon2/digest checks into stronger salt/boundary/encoding tests and moved unit schema/configuration tests under tests/unit. Replaced the weak two-request registration race with synchronized two/many/distinct controls. No meaningful positive/negative assertion was intentionally dropped. New source test catalog and requirement mapping are in [test-cases.md](test-cases.md).

## Reproduction and final gates

```sh
# Full suite, separate *_test DBs and isolated project:
./scripts/test-acceptance.sh
# A single ordered category:
./scripts/test-acceptance.sh --category concurrency
# Independent local checks and exact command logs:
python3 scripts/record-validation.py
# Negative control, leaving real source unchanged:
python3 scripts/demonstrate-refresh-regression.py
# Explicit dependency checks:
npm --prefix frontend audit --cache /tmp/campus-npm-cache
npm --prefix frontend audit --cache /tmp/campus-npm-cache --omit=dev
cd backend
UV_CACHE_DIR=/tmp/campus-uv-cache uv sync
uv run pip-audit
```

See [test-strategy.md](test-strategy.md) for one-case/file, coverage and Playwright headed/UI commands. Fix actual backend/browser failures before marking Phase 1 accepted; do not change expected security behavior to obtain green tests. Re-run the complete regression suite after any backend fix or further upgrade. Keep reports from separate attempts distinct.

Google OAuth remains configuration-dependent and live-unverified. Production HTTPS browser cookie enforcement, child-data protection, guardian consent, retention/deletion, deployment/edge rate limits, backup/restore and operational security remain separate launch requirements. Current password validation differs between Python Unicode classification and frontend ASCII regexes for some non-ASCII inputs; the added common-policy boundary tests cover ASCII inputs. Decide a documented Unicode policy before internationalized production use rather than silently changing it during testing.
