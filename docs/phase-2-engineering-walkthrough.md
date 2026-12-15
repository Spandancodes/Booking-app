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

## 2B · Follow a debate from draft to publication

The creator and reviewer work in different sessions. Suppose both have a tab open on the same debate. Reading the page gives neither person a permanent right to perform the next action. A valid write needs a permitted state transition, current institutional authority and the expected version. See the [transition and API table](api-design.md) and [attempt schema](database-design.md).

Run the following commands individually from the repository root. Each example below identifies the command by its final category or tool. Do not overlap PostgreSQL suites. The [acceptance report](acceptance-report.md) records final counts and the [workbook](testing-lab.md) gives experiments to reproduce.

```sh
./scripts/test-acceptance.sh --category unit
./scripts/test-acceptance.sh --category migration
./scripts/test-acceptance.sh --category database
./scripts/test-acceptance.sh --category api
./scripts/test-acceptance.sh --category security
./scripts/test-acceptance.sh --category concurrency
npm --prefix frontend test -- src/features/events src/features/auth/login-cache.test.tsx
./scripts/test-acceptance.sh
```

### Finite state machines and resource permissions

In [policy.py](../backend/app/modules/events/policy.py), TRANSITIONS is the set of legal edges. COMMANDS associates each named operation with its destination and permission. allowed_actions filters those operations by state, live grants, reviewer independence and elapsed end time. For example, a pending event can be approved or rejected. An administrator who created or submitted it cannot do either. Returning to draft is an explicit operation, and editing a published row directly conflicts.

[repository.managed_query](../backend/app/modules/events/repository.py) first limits the event to an approved host and checks management scope. [lifecycle.grants](../backend/app/modules/events/lifecycle.py) follows active memberships and the role-permission tables. The existing platform override still cannot defeat the independent reviewer check. The workspace shows eligible actions. Each command repeats authorization on the server. Role flags in request bodies cannot expand scope.

Run unit for test_scoped_actions and the existing transition matrix. Run security for test_no_self_or_foreign_review. Diagnose a missing button by comparing the workspace actions with the actor's host membership, creator ID and latest requester. A foreign event ID yields 404. A self-review within scope yields 403. A stale version yields 409.

### Version-bound review, locking and repeated requests

| Successful command | Event version | Effective approval attempt |
|---|---:|---|
| Create | 1 | None |
| Submit | 2 | Version 2 pending |
| Reject | 3 | Version 2 rejected with reason |
| Revise | 4 | Prior decision retained |
| Edit | 5 | No authority to publish |
| Resubmit | 6 | New attempt at version 6 |
| Approve | 7 | Version 6 approved |
| Publish | 8 | Publication relies on version 6 |

The integer version captures changes across HTTP requests. A PostgreSQL FOR UPDATE lock in managed_event serializes writers to one event during the transaction. [transition](../backend/app/modules/events/lifecycle.py) locks the event before the latest request. Waiting writers then compare their expected version with the locked row. One writer succeeds. A repeated command gets a conflict and adds no duplicate effect. This is safe retry behavior with a visible conflict, rather than cached replay of a successful response. After a lost response, fetch the current version before deciding whether to retry.

A revision must invalidate authorization even if the organizer restores the original title. The attempt stores the pending version, and matches_approval requires the current approved version to be exactly one higher. The fingerprint also covers material fields, category labels and private venue details. It uses normalized inputs, sorted category IDs and a deterministic JSON representation. Shared locks stabilize the referenced rows for the comparison. A change to a venue or category used by a pending, approved or published event conflicts. A digest can detect changes but cannot reconstruct old text. It is a consistency check, not a signature.

Run security for test_approval_cycle, test_material_change_blocks_publication and test_revision_needs_a_new_review_before_publication. Run concurrency for the seven parameterized test_concurrent_lifecycle cases. If a stale approval succeeds, compare the submitted version, locked event version and latest attempt. Avoid logging request bodies or session credentials.

### Transactions, indexes and audit evidence

A partial save would be misleading if an event became approved while its review was still pending. The FastAPI function-scoped dependency [session](../backend/app/db/session.py) encloses the event update, attempt mutation and [audit](../backend/app/modules/events/service.py) insert. Flushing checks constraints inside the transaction. On failure the dependency rolls the entire operation back. Audit entries identify actor, command and event. The review table holds the private feedback.

[Revision 0003](../backend/alembic/versions/0003_approval_history.py) uses unique (event_id, event_version) for attempt identity and a partial unique index on event_id for pending rows. The second index also catches an erroneous second submission under a different version. An event with recorded attempts cannot be silently deleted. Run migration for test_approval_migration_retains_draft and security for test_duplicate_pending_guard and test_failed_audit_rolls_back_review_and_event. Inspect the SQLSTATE and read from a fresh session. The rollback test then performs a real positive review.

### Public response validation and dynamic routes

At the Phase 2B checkpoint, the management paths return private configuration. See section 2C for the expanded visibility query. [public.discovery](../backend/app/modules/events/public.py) independently restricts the SQL query before paging. A visible row needs a public published root, an approved host, a publication time and the matching approved request two versions earlier. A slug alone is only unique per host. [The detail page](../frontend/src/app/events/[slug]/page.tsx) receives a slug with its event UUID appended. Both must match. Cancellation removes both public routes for that event. Children remain hidden in this milestone.

[PublicEvent](../backend/app/modules/events/schemas.py) explicitly projects permitted fields. The client checks the JSON again in [request](../frontend/src/features/events/data.ts) with Zod before rendering. This catches contract drift and keeps malformed fields out of the UI. Private data must already be absent on the wire. Run security for test_public_projection_and_cancellation and test_reviewed_references_and_production_gate. Run api for test_child_not_discoverable. Inspect the response keys, HTTP status and filter bounds. In production a closed listing is deliberate.

### React forms and local time

[Editor](../frontend/src/features/events/editor.tsx) retains React Hook Form values while moving between steps. The first step validates the host, title and time interval. The full [draftSchema](../frontend/src/features/events/form-schema.ts) checks deadlines, age bounds and team sizes. The payload omits inactive team and physical venue choices by sending null. Local datetime controls have no timezone offset. The form converts using the browser zone for the selected date, displays that zone, and preserves unchanged instants. A repeated local time at a daylight-saving fallback has no separate offset selector. Confirm the chosen local time before publication.

The editor freezes its starting version. A refetch while typing must not let stale text overwrite a more recent draft. On 409 the edit stays in the form and the explicit discard action reloads the server copy. Run the frontend command for the step, date and stale-editor tests. To debug, compare the form's initial version with the sent version and the conflict response. A date that fails to round-trip may have been normalized by the browser.

### Server state, actions and multi-user verification

[Organizer, Queue, EventWorkspace and Actions](../frontend/src/features/events/management.tsx) use queries for reads and mutations for commands. Each command sends the current version. An in-flight action disables the other buttons. A valid rejection needs a reason. Event keys share the events prefix so refreshEvents invalidates drafts, summaries, queues, history, public pages and catalog lookups together. Login and logout clear the existing QueryClient. The dashboard and queue assemble bounded API pages for exact counts. This can be expensive for very large hosts. Other browser contexts refresh on navigation, focus or explicit refresh. There is no cross-browser push channel.

Run the frontend command for conflict, rejection, cache and malformed-response tests. Run the full suite for [events.spec.ts](../frontend/e2e/events.spec.ts). Each fictional identity logs in through the actual application. Playwright keeps its authenticated state in memory and uses separate browser contexts. The reviewer sees the submitted content, the organizer refreshes and publishes, and a student opens a public page. Inspect the first failed URL and status in the sanitized network trace before changing selectors. A missing listing can indicate a stale tab, a status mismatch or an intentionally closed visibility gate. An empty assertion should follow a successful list response.

### Phase 2B results on December 16, 2026

The isolated run passed 77 unit, 4 migration, 6 database, 23 API, 58 security and 17 concurrency cases. All 34 Vitest cases passed. A separate run with `TZ=Asia/Kolkata` passed the eight event component cases and the login cache check. Both Chromium runs passed EVENT-01 through EVENT-06 alongside all six earlier journeys. See the [acceptance report](acceptance-report.md) for the case inventory and evidence locations.

## 2C · From a festival draft to an approved program

Use the commands in [experiments 26–32](testing-lab.md#phase-2c-practice) one at a time from the repository root. The [acceptance report](acceptance-report.md) records the final totals and the failures encountered during development. All examples use fictional institutions.

### 1. Can a public child escape a private festival?

Suppose Debate Final is published and the festival is still a draft. Checking only the final's visibility would leak it. The self-referencing composite FK in [0002](../backend/alembic/versions/0002_event_foundation.py) pairs the host with the parent ID. A child in another host cannot satisfy it. The database trigger follows ancestors using a recursive common table expression. UNION removes previously visited IDs. Finding the starting event proves a cycle. The institution advisory lock serializes competing tree changes. The trigger also checks both sides of an interval change, including shortening a festival around existing children.

[create_child](../backend/app/modules/events/agenda.py) reuses the locked parent and existing creation service. A creator cannot attach an arbitrary event by sending parent_event_id to the ordinary update route. [visible_ids](../backend/app/modules/events/public.py) starts with approved, published, public roots and recursively joins visible children. No hidden parent can be a stepping stone. The outer query applies discovery filters and pagination afterward. [lineage](../backend/app/modules/events/participation.py) walks upward for a specific program, file or eligibility check. It separately checks each audience and never accepts an invitation as authority over another level.

Trace test_ancestor_publication. The child goes from 404 to 200 and back to 404 without changing its own published row. test_concurrent_hierarchy_cycle uses two real transactions and expects one check violation. If discovery and detail disagree, compare the ancestor's host approval, current state and review version before inspecting React state.

### 2. Which overlap belongs in PostgreSQL?

Two organizers both read an empty room calendar. Both can pass a preflight query. The invariant spans different event rows, so locking either event cannot prevent the race. Half-open intervals A and B overlap exactly when A.start < B.end and B.start < A.end. At 11:00 a 10:00–11:00 session has already released the room. In [0004](../backend/alembic/versions/0004_agenda.py) PostgreSQL applies the equivalent range operator in a GiST exclusion constraint.

```sql
EXCLUDE USING gist (
    venue_id WITH =,
    tstzrange(start_at, end_at, '[)') WITH &&
) WHERE (exclusive_venue_use AND status='active')
```

btree_gist supplies the UUID equality operator class. PostgreSQL rejects a pair only when both comparisons hold for reserving rows. Online sessions cannot reserve a room. Non-exclusive entries are informational and may coincide with reserved space. Draft holds are real until removed or cancelled. Event cancellation releases its sessions by trigger. Completion requires elapsed time, so those intervals are already historical. Parent cancellation hides child programs while leaving separately owned child bookings intact. Remove unnecessary holds explicitly.

[save_slot](../backend/app/modules/events/agenda.py) checks session containment and room capacity while holding the event and a shared venue lock. Going the other direction, [replace_event and change_venue](../backend/app/modules/events/service.py) reject changes that would invalidate sessions or mutate protected venues. Run the database and concurrency exercises. A 23P01 exclusion violation explains a booking conflict. A 23514 check failure means the row itself is invalid. The HTTP layer maps integrity errors to a generic 409, so inspect SQLSTATE in a disposable test before assuming every 409 is an overlap.

### 3. Who may touch one session?

A verified host administrator may assign a student to run the schedule. That student can write the draft agenda without gaining general access to the review history. The account, host and membership are attributes. The role supplies a set of permitted operations. The event ID limits the assignment. Read [access, delegated_rights, assign and nested](../backend/app/modules/events/agenda.py) with [repository.managed_event](../backend/app/modules/events/repository.py). Owner and administrator scope remains on the accepted management query. The narrower assignment branch cannot be used for delegation, approval or issuance. nested checks the event on the stored object, even if its UUID exists.

Acquire the event row first for writes, recheck the grant, then acquire any membership and referenced resource locks. A membership lock prevents concurrent revocation from slipping between the authorization check and commit. Assignment revocation and writes serialize through the same event. Upload preflight takes no write lock while the client streams. The final write repeats authorization. No operation locks a whole child collection for parent approval. Linked room reads use stable UUID order. This limits contention and lock inversion. It cannot prove that no future code path can deadlock.

In test_concurrent_assignment_revocation either the authorized operation commits first or the grant disappears first. Both outcomes are legitimate. The important assertion is that a subsequent write fails and the session count matches the first committed operation. Also run test_membership_revocation_removes_specialist, which leaves the assignment itself present. When investigating 404, verify the current membership, assignment and resource ID together.

### 4. What exactly did the reviewer sign off on?

An organizer could previously change a separate agenda without modifying the title. [fingerprint](../backend/app/modules/events/lifecycle.py) now includes the parent reference, ordered session fields and rooms, validated eligibility, ordered institution IDs and ordered media identities, checksums, types and positions. Existing content such as rules, visibility, categories, ages and the primary venue remains in scope. Child descriptions belong to independent reviews. The effective inherited policy is always the intersection of separately reviewed layers. An ancestor revision withdraws effective access while it is in draft.

[change](../backend/app/modules/events/agenda.py) increments the draft's optimistic version in the same transaction as related writes and the audit row. All material edits require a draft. Return approved or published work to draft first. A pending review must be resolved. A stale editor receives 409. Operational assignments and invitations change no public content, so they leave the reviewed version intact. The independent-review check also excludes prior assignees.

For a draft at version 5, submit records 6, approval advances to 7, and publication advances to 8. The digest excludes those technical state changes. canonical_hash sorts object keys and keeps the accepted serialization for prior reviews. A checksum identifies bytes, not the safety of those bytes. test_stale_agenda_digest changes a session directly behind the API after approval. Publication must fail even though the version number still matches. To debug, compare the ordered field names and IDs inside the test process. Do not log private links or raw payloads.

### 5. Why not combine all the student's memberships?

A student has grade 11 at school A and a course at college B. A naive evaluator might combine them to satisfy a single-institution rule. [evaluate](../backend/app/modules/events/participation.py) evaluates each active membership independently across the entire chain and chooses the best outcome. An alternative within a dimension can match any listed value. Different dimensions and ancestor layers all apply. Empty ordinary arrays add no constraint. An explicitly restricted empty institution list admits nobody. A definite mismatch takes precedence over missing facts.

age_on compares calendar month and day at each event's UTC start date. A birthday during a multi-day event does not change that event's decision. An absent date of birth yields age_unknown. A guardian condition remains unresolved until a future consent workflow exists. The API projects reason codes only. The existing enrollment is a source of attributes, never proof of actual participation. test_age, test_enrollment_cannot_mix, test_eligibility_inheritance and test_student_eligibility_projection cover these distinctions. For a disagreement, reproduce with fictional profiles and evaluate each layer in isolation before combining them.

### 6. Why is the file operation outside SQL rollback?

The browser sends multipart/form-data through [api](../frontend/src/services/api.ts). The browser sets the boundary. A JSON header would prevent the server from finding the file part. [bounded and upload](../backend/app/modules/events/media.py) count streamed bytes, reject excess form parts and limit the actual file to 5 MiB. Starlette can spool parts to temporary storage. Validation and download integrity checks use bounded in-memory buffers. [validate](../backend/app/modules/events/storage.py) decodes JPEG or PNG, checks dimensions and pixel counts, applies orientation and encodes clean pixels. PDF brochures require a strict parse and reject encryption, forms and common active structures. Serve them as sandboxed attachments. This does not detect every malicious, resource-intensive or inappropriate file.

Local.save creates a fresh exclusive key with no client path, flushes and syncs data. Only then does the metadata point at that key. [session](../backend/app/db/session.py) removes staged bytes after an ordinary rollback. It retires previous bytes only after a successful commit. An uncertain commit leaves both files for recovery. If deletion fails, the API can no longer resolve the old metadata. A missing or corrupt object fails closed. The storage tests inject disk, database and deletion failures separately. Inspect checksums using [reconcile_media](../backend/scripts/reconcile_media.py) before taking recovery action. An S3-compatible implementation needs the same immutable key and compensation semantics.

### 7. Why must invitation acceptance be a POST?

An automated scanner may open the link first. [issue](../backend/app/modules/events/participation.py) sends a random 48-byte credential in the URL fragment through SMTP. Only its digest, recipient ID and lifecycle metadata persist in PostgreSQL. [Accept](../frontend/src/features/events/program.tsx) captures the fragment in memory, removes it from the visible URL and waits for confirmation. A signed-in CSRF-checked POST sends the secret in the body. accept checks identity, audience and ancestors, locks the invitation and checks expiry, revocation and prior use. Acceptance creates visibility only. The same secret cannot be used again. Neither the management projection nor audits contain it.

Use test_concurrent_invitation_acceptance for the single-consumer race and CONFIG-06 for the real inbox and separate accounts. An invalid, wrong-recipient, expired or used invitation yields a generic unavailable response. Debug with status and timestamps, never the credential. An accepted viewer can return to the authenticated detail URL while the grant and ancestor chain remain valid.

### 8. Where should the browser keep an unsaved edit?

[TimeForm and Panel](../frontend/src/features/events/configure.tsx) keep local input separate from the TanStack Query cache. React Hook Form handles local date fields. interval converts browser-local wall time to an instant and checks a round trip against normalization at a daylight-saving gap. The browser's timezone interpretation applies to ambiguous times. Panel pins its working version, disables writes while saving and remounts forms after successful invalidation. Save each section before changing another. A conflict leaves the current entries mounted for correction or explicit discard. Server capabilities determine which sections are visible. The API repeats every check. Existing identity changes clear private queries.

The component suite covers validation, disabled controls, replacements and conflicts. CONFIG-02 also checks the retained title after a real database rejection. If the session appears one day early, compare localInput, the outgoing ISO instant and the displayed timezone before changing the database. For an unexpectedly missing control, compare the configuration rights array with the authenticated membership in isolated test data.

### Recorded results for Phase 2C on December 16, 2026

The full command and repeat regression passed 291 distinct cases. All 231 prior cases were present. The 229 backend cases include 91 unit, 5 migration, 8 constraint, 26 API, 67 security, 27 concurrency and 5 storage cases. All 43 Vitest and 19 Chromium cases passed. The two event component files also passed all 17 cases in each of Asia/Kolkata and America/New_York. Those reruns do not add distinct tests. See the [acceptance report](acceptance-report.md) for the initial defects, fixes, infrastructure checks and production limits.
