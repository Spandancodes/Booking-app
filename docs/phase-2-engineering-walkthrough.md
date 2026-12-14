# Phase 2 engineering walkthrough

## 2A · From an institution membership to an editable draft

Start at [the ERD](erd.md) and [API contract](api-design.md). The implementation lives in [the events module](../backend/app/modules/events/). Run one category at a time with `./scripts/test-acceptance.sh --category unit`, substituting `migration`, `database`, `api`, `security` or `concurrency`. See the matching `.artifacts/backend-<category>.log`. Never run a second suite against the same database.

### Foreign keys and recursive trees

A valid venue UUID by itself says nothing about which school owns it. [Event](../backend/app/modules/events/models.py) references both institution_id and venue_id. PostgreSQL requires the pair to be unique on venues. The self-reference uses the same pattern for parent_event_id. Optional references allow an unassigned venue and a root event. A simple CHECK rejects self-parenting, but a chain A → B → A needs a traversal.

The [0002 migration](../backend/alembic/versions/0002_event_foundation.py) defines check_event_tree and check_category_tree. A recursive CTE starts with the proposed parent, then follows the parent of each visited row. Reaching the edited ID proves a cycle. UNION deduplicates IDs so even a malformed loop terminates. The event trigger checks both ends of a link. Otherwise shrinking a parent could strand an already valid child. Transaction advisory locks serialize tree checks for the same host, with a separate global key for the category tree. A hash collision can cause extra waiting. This design trades some write throughput for simple checks. No hierarchy editor is exposed for events yet.

Run [test_event_tree_constraints](../backend/tests/test_event_constraints.py) under database. Compare SQLSTATE 23503 for a foreign host with 23514 for an escaped time range or cycle. For categories, run test_category_tree_crud under api and inspect the 409 on the attempted loop. To inspect paths on a disposable database, substitute the intended root UUID as a bound value.

```sql
WITH RECURSIVE ancestors(id) AS (
  SELECT CAST(:parent_id AS uuid)
  UNION
  SELECT e.parent_event_id FROM events e JOIN ancestors a ON e.id = a.id
)
SELECT id FROM ancestors WHERE id IS NOT NULL
```

### Boundaries, constraints and secrets

[EventInput.check_configuration](../backend/app/modules/events/schemas.py) checks a complete candidate before writing. Aware instants remove ambiguity at timezone boundaries. Closing exactly at start is valid. Opening requires a later closing instant. A team requires two explicit bounds. SQL CHECK treats UNKNOWN as passing, so comparing a missing required bound with 2 alone would let an incomplete team through. Explicit IS NOT NULL predicates close that hole. Optional age, capacity and registration data describe future requirements. They do not enroll a user, evaluate a child, or establish consent.

Run test_invalid_event under unit and test_event_constraints under database. HTTP validation should produce 422, whereas direct invalid SQL should fail inside its own transaction. Inspect a failing variant's field and SQLSTATE before changing a constraint. Never put meeting links in human-readable descriptions. Private addresses appear only on authenticated venue management routes.

### State and resource permissions

[policy.py](../backend/app/modules/events/policy.py) separates a legal transition from authority to perform it. test_transition_matrix enumerates all 49 pairs. Only draft CRUD is wired. EventInput forbids extra fields and EventReplace adds only a version. This blocks attempts to supply a new status, owner or parent. The [decision record](architecture-decisions.md) documents future review actors and when changes require renewed approval.

[managed_query](../backend/app/modules/events/repository.py) filters to approved hosts. For non-platform actors it uses active membership → membership_roles → role_permissions → permissions. An organizer needs edit permission and authorship. Institution managers can manage host rows with edit and institution management grants. Credentials come from the existing verified dependency. A student guessing an ID receives the same 404 as a missing record. Revoking membership removes access even with a still valid login.

Run test_creator_loses_access_on_revocation and test_non_owner_cannot_see_or_change_drafts under security. If a denial unexpectedly succeeds, inspect the host, active membership and actual grants. Check the database again in a new session. The test fixture previously granted every permission to institution administrators. It now relies on migrated grants so an overbroad seed cannot hide behind a fixture.

### Atomic mutations and conflicting editors

[session](../backend/app/db/session.py) wraps the handler in an explicit transaction. [create_event and replace_event](../backend/app/modules/events/service.py) flush to obtain the row ID or generated values, replace junction rows and append an audit entry. A flush issues SQL inside that transaction. The dependency commits on success or rolls back on failure. The link primary key blocks duplicates. Deleting a draft cascades its links and leaves audit history intact.

A row lock serializes writers but cannot tell whether the second editor saw an old form. locked_draft first obtains FOR UPDATE and then compares the submitted version with the locked row. The winner increments the version. The other caller must reload after 409. A shared venue lock coordinates event capacity validation with capacity edits.

Run test_concurrent_event_updates under concurrency. A barrier aligns two independent ASGI requests immediately before the real row query. Expect 200 and 409, version 2, the winner's title and one update audit. If both win, inspect the lock and version comparison order. If both fail, inspect the session cookies and CSRF header without printing their values.

### Pagination, query costs and indexes

[list_events and views](../backend/app/modules/events/repository.py) apply access control and filters in SQL before ordering by start_at and UUID. Equal start times need the stable second key. The selected page drives one batched link lookup, avoiding one query per event. Filtering by a category uses a subquery so a multi-category event cannot consume multiple page positions. The start interval is half-open. Offset pagination is simple for small lists but deep offsets cost work and moving rows can shift page boundaries.

Run test_draft_crud_and_filters under api. Verify the second page, date upper bound and complete category set. Inspect EXPLAIN on a representative disposable dataset for host/start/id, owner/start/id and the reverse category index. Tiny fixtures often use sequential scans. [Database design](database-design.md) gives the index trade-offs. Measure before adding indexes.

### Migration testing and regression discipline

The Phase 1 baseline is 117 backend, 26 frontend and six browser cases. Unit and direct database scenarios were authored before the new module. The first unit attempt stopped at import because the module was absent. That establishes missing implementation only. Later passing assertions provide behavior evidence. The migration suite checks base-to-head, repeated head, schema drift, seeding twice and the populated 0001 round trip. Use [test_event_migration_preserves_phase_one](../backend/tests/test_migrations.py) to locate lost IDs, unexpected grants or duplicate seeds. Inspect the revision in the live readiness log separately. A fresh migration alone cannot establish preservation.

The existing runner discovers Phase 2A cases through the category hook in [conftest.py](../backend/tests/conftest.py). Categorized runs and the final regression deliberately repeat cases. Count each identifier once. Frontend and browser checks in 2A cover Phase 1. The [acceptance report](acceptance-report.md) records actual execution.

### Later exercises

React multi-step forms, TanStack Query mutation handling and cache invalidation belong to 2B. Multipart HTTP, content validation, safe file keys and private storage belong to 2C. Those implementations and their browser tests are outside this milestone.
