# Test cases and traceability

Each pytest nodeid is a stable executable identifier and is included as case_id in JUnit. Parametrization expands variants at collection; the source catalog below is not a claim about executed case counts. See the [acceptance report](acceptance-report.md) for actual execution counts.

## Requested business IDs

| IDs | Canonical coverage / policy |
|---|---|
| REG-01,02,03,08,09 | test_registration_storage_and_redacted_response plus test_concurrent_registration_invariants |
| REG-04,05,06,07 | test_invalid_inputs_and_anonymous_access, test_required_registration_fields_leave_database_unchanged and unit policy partitions |
| REG-10 | test_smtp_failure_rolls_back_and_redacts_errors, including no remaining verification token |
| TOK-01–04,08,09 | test_replay_does_not_revoke_unrelated_families and retained rotation/reuse integration |
| TOK-05–07 | retained expiry/logout tests and test_unknown_refresh_is_rejected_without_creation |
| MEM-01–03 | retained multi-institution request case and test_duplicate_membership_and_audit_invariants |
| MEM-04–09,11,13,14 | permission table, retained tenancy/role cases, invalid transitions and audit/no-side-effect assertions |
| MEM-10 | test_concurrent_membership_decisions_are_atomic |
| MEM-12 | Approved membership visibility in API/browser; no additional student-only resource exists, so that capability is not invented |
| E2E-01 | Full student registration, Mailpit verification, academic join, independent admin approval, same-context refetch, profile persistence and logout |
| E2E-02 | Forgotten password through Mailpit; old credential denied and new credential accepted |
| E2E-03 | Two contexts; only the selected session is revoked |
| E2E-04 | Anonymous/student administrative denial and a real second-origin browser boundary |
| E2E-05 | Same browser switches Alpha to Beta, private profile isolation and cookie inspection |
| E2E-06 | Invalid inputs and generic failed-login feedback |

## Backend source catalog

| Category | Test function | Source |
|---|---|---|
| security | `test_invalid_inputs_and_anonymous_access` | [backend/tests/test_acceptance.py:23](../backend/tests/test_acceptance.py#L23) |
| security | `test_verification_single_use_and_privacy` | [backend/tests/test_acceptance.py:30](../backend/tests/test_acceptance.py#L30) |
| security | `test_forgot_password_generic_and_reset_revokes_sessions` | [backend/tests/test_acceptance.py:48](../backend/tests/test_acceptance.py#L48) |
| security | `test_password_change_revokes_all_sessions` | [backend/tests/test_acceptance.py:63](../backend/tests/test_acceptance.py#L63) |
| security | `test_expired_access_and_refresh` | [backend/tests/test_acceptance.py:69](../backend/tests/test_acceptance.py#L69) |
| concurrency | `test_concurrent_refresh_is_strict_reuse_detection` | [backend/tests/test_acceptance.py:81](../backend/tests/test_acceptance.py#L81) |
| security | `test_logout_revokes_family_and_clears_cookies` | [backend/tests/test_acceptance.py:101](../backend/tests/test_acceptance.py#L101) |
| security | `test_session_owner_and_revocation` | [backend/tests/test_acceptance.py:110](../backend/tests/test_acceptance.py#L110) |
| security | `test_csrf_protection` | [backend/tests/test_acceptance.py:121](../backend/tests/test_acceptance.py#L121) |
| security | `test_rate_limit_and_generic_credentials` | [backend/tests/test_acceptance.py:131](../backend/tests/test_acceptance.py#L131) |
| security | `test_production_cookie_attributes` | [backend/tests/test_acceptance.py:138](../backend/tests/test_acceptance.py#L138) |
| security | `test_suspended_user_cannot_use_existing_session` | [backend/tests/test_acceptance.py:148](../backend/tests/test_acceptance.py#L148) |
| security | `test_expired_verification_and_reset_links` | [backend/tests/test_acceptance.py:155](../backend/tests/test_acceptance.py#L155) |
| security | `test_google_disabled_without_credentials` | [backend/tests/test_acceptance.py:167](../backend/tests/test_acceptance.py#L167) |
| migration | `test_migration_roundtrip_and_metadata` | [backend/tests/test_acceptance.py:172](../backend/tests/test_acceptance.py#L172) |
| security | `test_smtp_failure_rolls_back_and_redacts_errors` | [backend/tests/test_acceptance.py:191](../backend/tests/test_acceptance.py#L191) |
| security | `test_registration_and_reset_rate_limits` | [backend/tests/test_acceptance.py:201](../backend/tests/test_acceptance.py#L201) |
| security | `test_invalid_access_signature` | [backend/tests/test_acceptance.py:209](../backend/tests/test_acceptance.py#L209) |
| security | `test_google_state_rejected_before_external_exchange` | [backend/tests/test_acceptance.py:213](../backend/tests/test_acceptance.py#L213) |
| concurrency | `test_revocation_serializes_with_concurrent_refresh` | [backend/tests/test_acceptance.py:227](../backend/tests/test_acceptance.py#L227) |
| api | `test_registration_storage_and_redacted_response` | [backend/tests/test_api_contracts.py:12](../backend/tests/test_api_contracts.py#L12) |
| api | `test_required_registration_fields_leave_database_unchanged` | [backend/tests/test_api_contracts.py:25](../backend/tests/test_api_contracts.py#L25) |
| api | `test_rejected_csrf_does_not_mutate_profile` | [backend/tests/test_api_contracts.py:32](../backend/tests/test_api_contracts.py#L32) |
| api | `test_cookie_lifetime_and_scope` | [backend/tests/test_api_contracts.py:44](../backend/tests/test_api_contracts.py#L44) |
| api | `test_unknown_refresh_is_rejected_without_creation` | [backend/tests/test_api_contracts.py:60](../backend/tests/test_api_contracts.py#L60) |
| api | `test_signed_malformed_session_claim_returns_401` | [backend/tests/test_api_contracts.py:67](../backend/tests/test_api_contracts.py#L67) |
| api | `test_oauth_only_rejects_password_login` | [backend/tests/test_api_contracts.py:76](../backend/tests/test_api_contracts.py#L76) |
| database | `test_not_null_and_controlled_values` | [backend/tests/test_constraints.py:18](../backend/tests/test_constraints.py#L18) |
| database | `test_email_unique_constraint` | [backend/tests/test_constraints.py:25](../backend/tests/test_constraints.py#L25) |
| database | `test_foreign_key_and_composite_constraints` | [backend/tests/test_constraints.py:32](../backend/tests/test_constraints.py#L32) |
| database | `test_schema_inventory_and_column_contract` | [backend/tests/test_constraints.py:41](../backend/tests/test_constraints.py#L41) |
| security | `test_permission_decision_table` | [backend/tests/test_decisions.py:12](../backend/tests/test_decisions.py#L12) |
| security | `test_inactive_membership_cannot_supply_permissions` | [backend/tests/test_decisions.py:32](../backend/tests/test_decisions.py#L32) |
| security | `test_multiple_tenant_roles_do_not_leak_authority` | [backend/tests/test_decisions.py:38](../backend/tests/test_decisions.py#L38) |
| concurrency | `test_concurrent_membership_decisions_are_atomic` | [backend/tests/test_decisions.py:50](../backend/tests/test_decisions.py#L50) |
| security | `test_duplicate_membership_and_audit_invariants` | [backend/tests/test_decisions.py:74](../backend/tests/test_decisions.py#L74) |
| security | `test_invalid_membership_state_transitions` | [backend/tests/test_decisions.py:84](../backend/tests/test_decisions.py#L84) |
| security | `test_cross_institution_role_assignment_has_no_side_effects` | [backend/tests/test_decisions.py:94](../backend/tests/test_decisions.py#L94) |
| api | `test_registration_login_rotation_and_reuse` | [backend/tests/test_integration.py:14](../backend/tests/test_integration.py#L14) |
| api | `test_verification_reset_and_deactivation` | [backend/tests/test_integration.py:35](../backend/tests/test_integration.py#L35) |
| api | `test_permission_boundaries` | [backend/tests/test_integration.py:52](../backend/tests/test_integration.py#L52) |
| api | `test_membership_requests_approval_multiple_roles_and_institutions` | [backend/tests/test_integration.py:75](../backend/tests/test_integration.py#L75) |
| migration | `test_repeated_migration_preserves_existing_data` | [backend/tests/test_migrations.py:6](../backend/tests/test_migrations.py#L6) |
| concurrency | `test_concurrent_registration_invariants` | [backend/tests/test_races.py:13](../backend/tests/test_races.py#L13) |
| security | `test_replay_does_not_revoke_unrelated_families` | [backend/tests/test_sessions.py:9](../backend/tests/test_sessions.py#L9) |
| security | `test_selective_revocation_preserves_current_session` | [backend/tests/test_sessions.py:34](../backend/tests/test_sessions.py#L34) |
| security | `test_cross_institution_mutations_and_membership_rejection` | [backend/tests/test_tenancy.py:13](../backend/tests/test_tenancy.py#L13) |
| security | `test_revoked_admin_membership_loses_permission_immediately` | [backend/tests/test_tenancy.py:28](../backend/tests/test_tenancy.py#L28) |
| security | `test_institution_verification_and_privileged_role_scope` | [backend/tests/test_tenancy.py:37](../backend/tests/test_tenancy.py#L37) |
| security | `test_institution_verification_rejection` | [backend/tests/test_tenancy.py:66](../backend/tests/test_tenancy.py#L66) |
| unit | `test_test_environment_rejects_development_database` | [backend/tests/unit/test_config.py:7](../backend/tests/unit/test_config.py#L7) |
| unit | `test_invalid_configuration_does_not_display_credentials` | [backend/tests/unit/test_config.py:12](../backend/tests/unit/test_config.py#L12) |
| unit | `test_database_guard_rejects_unsafe_targets` | [backend/tests/unit/test_config.py:22](../backend/tests/unit/test_config.py#L22) |
| unit | `test_production_rejects_placeholder_secrets` | [backend/tests/unit/test_config.py:27](../backend/tests/unit/test_config.py#L27) |
| unit | `test_password_salts_and_plaintext_exclusion` | [backend/tests/unit/test_crypto_policy.py:9](../backend/tests/unit/test_crypto_policy.py#L9) |
| unit | `test_wrong_password_with_valid_hash` | [backend/tests/unit/test_crypto_policy.py:22](../backend/tests/unit/test_crypto_policy.py#L22) |
| unit | `test_malformed_password_hash_fails_closed` | [backend/tests/unit/test_crypto_policy.py:30](../backend/tests/unit/test_crypto_policy.py#L30) |
| unit | `test_password_length_boundaries` | [backend/tests/unit/test_crypto_policy.py:36](../backend/tests/unit/test_crypto_policy.py#L36) |
| unit | `test_password_equivalence_partitions` | [backend/tests/unit/test_crypto_policy.py:47](../backend/tests/unit/test_crypto_policy.py#L47) |
| unit | `test_graduation_year_boundaries` | [backend/tests/unit/test_crypto_policy.py:53](../backend/tests/unit/test_crypto_policy.py#L53) |
| unit | `test_random_tokens_have_stable_nonplaintext_digests` | [backend/tests/unit/test_crypto_policy.py:63](../backend/tests/unit/test_crypto_policy.py#L63) |
| unit | `test_generated_access_token_claims` | [backend/tests/unit/test_jwt.py:34](../backend/tests/unit/test_jwt.py#L34) |
| unit | `test_expired_token_rejected` | [backend/tests/unit/test_jwt.py:44](../backend/tests/unit/test_jwt.py#L44) |
| unit | `test_invalid_signature_rejected` | [backend/tests/unit/test_jwt.py:50](../backend/tests/unit/test_jwt.py#L50) |
| unit | `test_payload_tampering_rejected` | [backend/tests/unit/test_jwt.py:55](../backend/tests/unit/test_jwt.py#L55) |
| unit | `test_required_claims_rejected` | [backend/tests/unit/test_jwt.py:65](../backend/tests/unit/test_jwt.py#L65) |
| unit | `test_malformed_claims_rejected_safely` | [backend/tests/unit/test_jwt.py:72](../backend/tests/unit/test_jwt.py#L72) |
| unit | `test_public_registration_cannot_accept_role_fields` | [backend/tests/unit/test_security.py:6](../backend/tests/unit/test_security.py#L6) |

## Retained and consolidated tests

Existing integration, verification/reset, expiry, CSRF, login rate limit, suspended-user, Google-disabled/state and tenancy cases remain. Existing six frontend tests remain. Original basic password/digest assertions were consolidated into dedicated salt/boundary/digest unit cases; public role-field rejection remains as a parametrized unit case. The earlier two-request registration race was replaced with the stronger synchronized two/many/distinct-email test. Reusable tenant setup now consumes the real migration catalog rather than recreating/deleting it.

Mocks in component tests replace only API/router boundaries; Zod, React Hook Form, React Query and the rendered DOM remain real. The API client tests mock fetch and Web Locks to verify client orchestration; they do not prove PostgreSQL locks. The temporary regression experiment removes only client single-flight coordination in a separate copy and must make its designated test fail.

## Phase 2A additions

| Cases | Source | Layer |
|---:|---|---|
| 23 | [Policy, configuration, timezone and coordinate cases](../backend/tests/unit/test_event_policy.py) | Unit |
| 1 | [Populated upgrade and downgrade](../backend/tests/test_migrations.py) | Migration |
| 2 | [Direct SQL constraints and hierarchy](../backend/tests/test_event_constraints.py) | Database |
| 4 | [Management and taxonomy](../backend/tests/test_event_api.py) | API |
| 5 | [Denied operations, ownership and revocation](../backend/tests/test_event_security.py) | Security |
| 1 | [Simultaneous draft edits](../backend/tests/test_event_security.py) | Concurrency |

## Phase 2B additions

| Cases | Source | Layer |
|---:|---|---|
| 10 | [Completeness, review fingerprint and command matrix](../backend/tests/unit/test_lifecycle_policy.py) | Unit |
| 1 | [Retain draft and category on 0002 upgrade](../backend/tests/test_migrations.py) | Migration |
| 3 | [Completion, hidden children and incomplete drafts](../backend/tests/test_lifecycle_api.py) | API |
| 11 | [Review, publication, authority, rollback, production gate and private audiences](../backend/tests/test_lifecycle.py) | Security |
| 7 | [Contending lifecycle operations](../backend/tests/test_lifecycle.py) | Concurrency |
| 8 | [Editor, review, cache and public validation](../frontend/src/features/events/events.test.tsx) | Vitest |
| 6 | [Creation, publication, discovery, rejection, tenant denial and cancellation](../frontend/e2e/events.spec.ts) | Chromium |

The existing account-switch test also verifies event workspace and review queue removal. It is counted once in the original baseline.

## Phase 2C traceability

| Risk | Executable cases |
|---|---|
| Losing historical actors or decisions on upgrade | [test_configuration_migration_retains_review](../backend/tests/test_migrations.py) compares UUIDs and digest, verifies table counts and publishes the retained approval |
| Double booking, duplicate assignments, broken references or invitation chronology | [PostgreSQL constraints](../backend/tests/test_configuration_constraints.py) check SQLSTATE 23503, 23505, 23514 and 23P01 |
| Time boundaries, eligibility and scoped rights | [Unit policy cases](../backend/tests/unit/test_participation.py) use leap-day dates, incompatible enrollments, canonical hashes and offset-aware times |
| File validation and filesystem failures | [Content cases](../backend/tests/unit/test_files.py) and [storage cases](../backend/tests/test_storage.py) check parsing, replacement, order, retrieval, compensation and orphan detection |
| Exposure of sensitive data | [API cases](../backend/tests/test_configuration_api.py) verify meeting-link exclusion, membership projection and release of reservations |
| Ancestor, delegated or nested-resource bypass | [Configuration cases](../backend/tests/test_configuration.py) exercise hidden ancestors, mismatched IDs, specialist revocation and independent writes |
| Replay or stale publication | [Invitation and review cases](../backend/tests/test_access_rules.py) exercise expiry, revocation before and after use, wrong recipient, stale digest and concurrency |
| Browser form state | [Configuration components](../frontend/src/features/events/configure.test.tsx) cover intervals, child payload, conditional controls, pending writes, conflicts, file feedback, replacement and invalid email |
| Cross-service contracts | [Browser cases](../frontend/e2e/events.spec.ts) cover CONFIG-01 festival children, 02 adjacent allocation, 03 assignment scope, 04 eligibility, 05 approved media, 06 invitation and 07 renewed approval |

See [the laboratory](testing-lab.md#phase-2c-practice) for exact commands, expected invariants and debugging steps.

## Phase 2D and 2E traceability

The [hardening matrix](phase-2d-acceptance.md) explains the six additional 2D cases. The following rows map the 2E risks to executable files.

| Risk | Exercise | Required result |
|---|---|---|
| Untrusted identity or fields | backend/tests/unit/test_artist_validation.py | Unknown claims, wrong template fields and invalid billing rejected |
| Old schema and upgraded data | backend/tests/test_migrations.py | Preserve the earlier draft, category link and approval hash. Reseeding keeps the same catalog. |
| Cross-event reference | backend/tests/test_constraints.py | Foreign key and uniqueness failures have the expected SQLSTATE |
| Unauthorized edit, profile drift | backend/tests/test_artists.py and test_storage.py | Foreign editor denied. Text and portrait changes suppress publication until review. |
| Concurrency, stale decisions, hidden sets and age | backend/tests/test_program.py | At most one conflicting allocation commits. Stale publication fails. Hidden sets and restricted descendants remain hidden. |
| Client state | frontend/src/features/events/entertainment.test.tsx | Encoded search, selected genres, local timetable, stage filtering, retained edit and invalidation |
| ENT-E2E-01 | frontend/e2e/events.spec.ts | Verify a portrait, bill a headliner and support, publish, check the student timetable and artist profile |
| ENT-E2E-02 | Festival | Two child events, two stages, two days and successful correction of a stage conflict |
| ENT-E2E-03 | Independent sessions | Another authorized manager is blocked at the same time and succeeds at the adjacent boundary |
| ENT-E2E-04 | Publication | Replacement performer requires revision and a new decision |
| ENT-E2E-05 | Authorization | Foreign administrator cannot read another organizer's draft lineup, see their editable profile or enter platform review |
| ENT-E2E-06 | Audience | Unknown age cannot open adult-only content. An all-ages DJ event remains visible. |

## Phase 3 traceability

| Source | Cases | Principal assertions |
|---|---:|---|
| backend/tests/unit/test_discovery.py | 48 | Input normalization, date boundaries, timezone, invalid requests, typed binds, redaction, authentication and production gate |
| backend/tests/test_discovery_api.py | 27 | Cross-domain retrieval, proximity, pagination, artist and parent restrictions, saved edges, concurrent interest replacement, lifecycle changes, topics and trending threshold |
| backend/tests/test_migrations.py | 1 new | Upgrade, preservation digests, indexes, downgrade and return to head |
| frontend/src/features/discovery/market.test.tsx | 12 | Debounce, suggestions, card content, URL state, filters, paging, loading, empty/error states, preferences, isolation and navigation |
| frontend/e2e/events.spec.ts | 13 | DISCOVERY-E2E-01–05 search, 06–09 personalization, 10 lifecycle, 11 restrictions, 12 account switch, 13 mobile |

The existing migration preservation case now checks both the 34-table snapshot including tracking at 0008 and the 38-table snapshot at head. The existing authentication approval journey checks the member name while locating the same account by ID. [Execution status](acceptance-report.md) is recorded separately.
