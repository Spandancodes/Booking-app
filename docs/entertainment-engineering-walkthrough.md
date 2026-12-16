# Laboratory · From a DJ profile to an approved timetable

Use the repository root. Run only one acceptance command at a time. The test project uses campus_test for browsers and campus_unit_test for Pytest. Test fixtures check the database identity before destructive work. The [Phase 2D report](phase-2d-acceptance.md) records the hardening baseline and [Phase 2E report](phase-2e-acceptance.md) records the final distinct counts, coverage and operational checks. Focused runs below overlap.

## 1. Give the DJ a profile without creating a login

Imagine a college organizer enters DJ Photon in two festivals. Copying a biography into both events would complicate edits. Giving the DJ a user account would conflate a claim with a permission. Open [artists/models.py](../backend/app/modules/artists/models.py) and trace Artist.created_by to the submitting user, then ArtistGenre to Genre. ArtistGenre uses both foreign keys as its primary key. A musician can play House and Techno and another artist can share either tag. The category DJ nights classifies the event. It does not dictate the music or an age policy.

In [artists/router.py](../backend/app/modules/artists/router.py), create calls require_host. An edit locks the profile, checks the submitting identity and current grant, and checks its version. save replaces genre links and returns the profile to pending. An independent platform reviewer can verify, reject or archive. The public projection has no creator IDs, file keys or credentials. A new user cannot claim a profile. Different people can share a stage name, so exact repeats by a creator at the same institution are constrained and possible impersonation requires human review. A verified badge here means local review only.

The immutable slug has a random suffix to keep old links stable. directory filters before offset and limit. project hydrates all genre labels for a page in a second query. For search slowdowns, compare PostgreSQL plans for an exact type and a middle-of-name match. A B-tree cannot generally serve the latter efficiently. Measure catalog size and latency before adding search infrastructure.

Run the following separately.

```sh
./scripts/test-acceptance.sh --category unit
./scripts/test-acceptance.sh --category api
./scripts/test-acceptance.sh --category storage
```

Look for test_verified_directory_and_recheck and test_artist_portrait_requires_new_review. The first foundation batch passed 13 cases. The next passed 15 including the portrait and validation checks. A useful debugging sequence is to check status, current version and creator grant before inspecting image bytes. The image endpoint uses the same bounded parser and sanitized raster validation as event posters. The database session retires the old key only after commit. [reconcile_media.py](../backend/scripts/reconcile_media.py) includes both media owners. Run cleanup only offline with a backup. A checksum detects byte changes. It cannot establish safe content or rights to use an image.

## 2. Try mixing IDs from different festivals

Read [revision 0008](../backend/alembic/versions/0008_program.py) alongside the [ER diagram](erd.md). A performance referencing a valid stage UUID could still reference a different festival. The composite foreign key pairs the stage with event_id. Matching constraints on the billing and session close the other two paths. The nested helper returns 404 at the HTTP boundary. The database rejects inconsistent direct inserts even if an application writer makes a mistake.

```sh
./scripts/test-acceptance.sh --category migration
./scripts/test-acceptance.sh --category database
```

In test_performance_composite_references each deliberately invalid write gets its own transaction. Look for SQLSTATE 23503 when the event changes and 23505 when a genre link repeats. The focused constraint and program batch passed 10 checks. For failure diagnosis inspect the constraint name in a disposable session. A failed transaction has to roll back before further queries.

The first 0008 run passed 37 and failed one. test_approval_migration_retains_draft used db.add(draft) followed by flush against revision 0002. SQLAlchemy's implicit RETURNING then asked for the new server-default program_config. The corrected fixture uses Event.__table__.insert().values(...).returning(Event.id), naming only historical fields. The post-upgrade test still reads the complete draft and category relationship. The rerun passed all 22 selected tests. A migration test must be able to populate the schema that actually existed at its starting revision.

## 3. Race two bookings

Open [program.allocate](../backend/app/modules/artists/program.py). Say two organizers request the same performer at 10:00. Each can lock its own event and see no conflict unless they also coordinate on one common resource. The transaction first locks the draft, then checks the nested references, then locks the artist. The next SELECT under PostgreSQL READ COMMITTED sees any competing booking committed while this transaction waited. No request acquires a second event lock. Fingerprint validation reads artists in UUID order. A failed change rolls back the event version, associations and audit together.

Intervals overlap when existing.start_at < proposed.end_at and existing.end_at > proposed.start_at. The strict inequalities allow a 10:30 handover. A distinct session cannot occupy the same stage or book the same artist during that interval. Multiple billings can share one session and one stage. The composite uniqueness rule prevents billing one artist twice in that session. The session supplies the start, end, venue and duration. Two stages can share a venue with non-exclusive sessions. A whole-venue hold still uses the original PostgreSQL exclusion constraint. Stage capacity limits a session, and simultaneous attendance across stages is outside this scheduling model.

A confirmed or announced artist linked to an active session reserves availability even while the event is a draft. Removing the performance link releases that reservation. Unlink before changing or cancelling a linked session, withdrawing a performer or moving an allocated stage. Review the generic session title before publishing it separately. The system cannot determine external availability. Direct writers that ignore the lock protocol can defeat artist conflict prevention. Restrict database writes to the application.

```sh
./scripts/test-acceptance.sh --category concurrency
./scripts/test-acceptance.sh --category security
```

Read [test_program.py](../backend/tests/test_program.py). test_concurrent_artist_reservations sends independent requests against different events and asserts one stored performance and versions 4 and 5. test_concurrent_stage_reservations isolates the event lock and checks the losing write did not advance the version. test_collaboration_and_stage_conflict retries against a fresh version and verifies that sharing a slot works. All eight program tests passed in the focused run. If a race fails, inspect event versions, artist IDs and session intervals in the isolated transaction history. The same 409 can mean stale form data or a real overlap.

## 4. Ask what the reviewer approved

Billing order controls the poster. Chronological order controls the timetable. Multiple headliners are permitted. In a draft, an organizer may change an announcement between draft, confirmed, announced and withdrawn. Only confirmed and announced rows may have performance links. Only announced, verified artists on visible published events reach the audience. The public program omits the underlying linked session title, including when a performer remains confidential.

Trace [lifecycle.fingerprint](../backend/app/modules/events/lifecycle.py) into program.material. The function orders rows by ID and excludes technical timestamps. An empty program adds no digest member, preserving earlier approvals. The snapshot stores the billed name, slug and genre labels. Current biographies and portraits remain independently moderated on profile pages. Updating a biography temporarily hides the artist pending verification. A reviewed event retains its own billing text. To adopt a new billing identity, revise the event and replace its association.

The state graph remains draft → pending approval → approved → published. Rejection leads through revision and resubmission. A material change requires returning to draft. A lifecycle command increments the technical version. The digest still represents the content. test_concurrent_lineup_and_approval changes billing order through a direct database update without touching the event version. Publication must return 409. test_concurrent_decisions_freeze_performances_and_withdrawals checks both approval and publication against conflicting writes. Check the stored review version and sorted material projection before suspecting a hash mismatch. Never restore publication by manually editing a digest.

## 5. Configure a festival or a field trip

The Details validator in program.py requires exactly the field set for the selected kind. A marathon requires positive distance and cutoff within the documented code bounds. An excursion records transport, supervision, destination and return arrangements. MUN uses committees, agenda and procedure. Hackathons capture tracks, submission format and judging criteria. Sports use discipline, match format and equipment. Academic programs describe subject, assessment and permitted materials. Entertainment includes show format and entry requirements. Use general for an event without extra fields. These fields are reviewed and published. Do not enter personal contact details, confidential itineraries or private links. test_program_shape submits each shape and verifies that an extra approval claim is rejected.

Audience policy is explicit. Standard uses the existing participation rules. All ages cannot contradict age limits. Age restricted requires a minimum in the event editor. Supervised records the organizer's declared policy. Adult only excludes the event and descendants from anonymous discovery and checks recorded age today on authenticated audience reads. Eligibility applies at least 18 on the event date. test_adult_parent_hides_children checks missing birth information and both program routes. This is an intentionally conservative development gate. A supplied birth date is insufficient production age assurance. Existing guardian and membership restrictions remain independent. No software here collects consent or guarantees supervision.

## 6. Follow the browser request

Open [artists.tsx](../frontend/src/features/events/artists.tsx), [lineup.tsx](../frontend/src/features/events/lineup.tsx) and [program.tsx](../frontend/src/features/events/program.tsx). The organizer dashboard links to profile management. A platform reviewer uses /admin/artists for the queue and genre controls. On event preview choose Lineup and program. Use Manage sessions for local start and end dates. Choose a session, verified performer and optional matching stage. The form sends only identifiers for timing. Timetable formats the authoritative timestamps locally and groups by local day.

Zod validates responses. The program field list comes from the server. A mutation holds the fieldset disabled until refreshEvents invalidates the shared query prefix. A failed version check leaves the form mounted so the organizer can compare the attempted edit with a refreshed copy. Successful version changes remount form defaults. Private data follows the existing query-client clearing on account changes.

```sh
(cd frontend && npm test -- src/features/events/entertainment.test.tsx)
./scripts/test-acceptance.sh
```

The focused Vitest run passed four cases. One injects a 409 and checks the stage name remains, then verifies successful invalidation. The browser suite uses independent signed-in contexts, real sessions and PostgreSQL. ENT-E2E-01 initially waited for an exact label that included option text. The network trace showed a successful artist lookup. Switching to the combobox role with accessible name Performer fixed selection. ENT-E2E-03 switched contexts before navigation had settled. Waiting for the preview URL and following the lineup link fixed that race. The first two and then remaining four journeys passed in focused reruns. Inspect masked screenshots and method/status traces in .artifacts/failures when reproducing. Never enable raw credential recording to debug a selector.
