# Architecture decisions for Phase 2A and 2B

## Scope and integration

The explicit Phase 2A request supersedes the previous Phase 1-only milestone limit. All isolation, authentication and deployment safeguards continue. Keep events, taxonomy and venues in one events module in the FastAPI monolith. A single request transaction covers the event, links and audit. SQLAlchemy supplies typed reads and Alembic freezes PostgreSQL DDL. The accepted 0001 migration stays unchanged.

## Identity and authorization

Use the existing verified cookie session. Approved host status, active membership and permission joins determine access at query time. Organizers create and edit their own drafts. Institution administrators also manage other drafts through institution.manage. Global platform administrators retain their existing override. Category writes additionally check the platform grant. Students have no event write permission. A venue address is available only in host management scope. Never store confidential meeting credentials in descriptions.

## State and authority

The following is a design contract for later lifecycle handlers. In 2A only draft creation, replacement and deletion are exposed. The pure transition predicate is tested separately. A legal edge never substitutes for an actor check.

| Source | Target | Authorized actor in planned workflow |
|---|---|---|
| draft | pending_approval | Authorized owner or host manager |
| pending_approval | approved or rejected | Independent host reviewer with events.approve, excluding creator and organizers |
| rejected | draft | Authorized editor correcting the event before another submission |
| approved | published | Authorized owner or host manager with events.publish |
| approved or published | draft | Authorized editor explicitly withdrawing approval before changing content |
| approved or published | cancelled | Authorized owner or host manager with events.cancel and a reason |
| published | completed | Authorized host manager after the scheduled end |

Cancelled and completed are terminal. Changes to event content, dates, eligibility, visibility, category links, venue, schedules, media and organizer assignments must withdraw any existing approval before the modified version can appear. The later publication workflow must also protect referenced venue changes, verify the complete parent chain and enforce production safety gates. No approval or public exposure is enabled yet.

## Storage and concurrency

Use UUID foreign keys scoped by institution for venues and parent events. Keep event slugs unique per host. Composite keys cost extra index space but remove application-only tenant checks. An integer version and row lock prevent last-writer-wins on draft edits. Category tree writes take a transaction advisory lock. Event tree checks serialize relevant changes per institution. Taxonomy and venues use full replacements without client-side version tokens in this milestone. No new infrastructure or binary storage was introduced.

## Phase 2B decisions

The 2A transition table now drives [lifecycle.py](../backend/app/modules/events/lifecycle.py). Changes stay in the modular monolith. A submission freezes the review version. Every successful command increments the event version once, including approval. Publication checks both the previous review version and a SHA-256 digest of canonical event inputs, category IDs, names and slugs, and venue details. The digest detects content drift. It is neither a credential nor an archival copy of prior event text. The history records actors, versions, decisions, times and feedback. A prior decision cannot publish a later revision.

The server derives the action list and re-evaluates it on each write. Event access first requires the existing verified management scope. The reviewer cannot be the creator or the submitter, even under the platform override. A host manager can mark a published event complete after its end. The API does not auto-complete events.

The Phase 2B public read model was distinct from management. At that revision only top-level, explicitly public, approved and published events with approved hosts and matching approval versions appear. A cancelled, withdrawn or completed listing disappears and its public URL returns 404. The organizer retains the state and cancellation reason. Restricted visibility has no public detail view. At 0003 all children were hidden. The Phase 2C policy below supersedes that restriction. Production discovery remains disabled pending safeguarding review.

An event with approval records retains those records via a restrictive foreign key. Returning it to draft preserves history. Deleting such a draft conflicts. Venue and category updates cannot alter pending, approved or published events. First withdraw or resolve the affected reviews. No participant records, payments, invitations or file storage are involved.

## Phase 2C · Independent reviews and shared resources

A festival is a container. The child edge is immutable via HTTP. Every child needs its own host-authorized creator and review. The parent review covers the parent program, never the independent child programs. Publication alone does not confer discovery. A recursive query walks from visible roots through visible edges. Cancellation suppresses descendants without rewriting their decisions or deleting history. Ancestor eligibility is a live additional restriction, never an alternative grant. A parent's policy is reviewed at the parent. Its withdrawal hides descendants until renewed approval. Descendants keep their own independent reservations.

Revision 0004 uses btree_gist to combine UUID equality and half-open time ranges. Only active sessions explicitly requesting exclusive use reserve a venue, including draft holds. Non-reserving listings make no space guarantee. Cancellation releases reservations. A festival range never books a room. The database is the final arbiter for simultaneous bookings. Deployment requires permission to install the trusted extension or DBA preinstallation. Downgrading leaves this shared extension intact.

Assignment is operational. Institution administrators use events.assign. Only active verified users with an active host membership may receive a task. Lead can manage sessions, media and participation rules. Coordinator can manage sessions and media. Specialists can manage their named area only. No assignment cascades or grants core editing, review, publication, invitation issuance or delegation. Former and current delegates are excluded from independent review. Write requests lock the event before checking the current assignment and taking shared membership locks. Revocation uses the same event lock. Session and policy edits require a matching draft version. They share the request transaction with audit and version updates.

### Policy, delivery and media

One active enrollment must match the complete chain. Use OR within each dimension and AND across dimensions and ancestors. Verified membership means active membership in an approved institution for an email-verified account. It cannot attest that academic claims were independently checked. School/college/university come from that membership's institution. Age is evaluated once per layer at its UTC start date. Leap-day birthdays advance on March 1 in non-leap years. Explicit restricted plus no institutions rejects all. Missing required values and pending guardian consent produce insufficient information unless a definite mismatch takes precedence. Recheck at any future registration boundary.

Each invitation is operational and recipient-bound. Current approved visibility still governs access after a revision. Expiry also terminates accepted access. Issuance uses the existing synchronous SMTP transaction pattern. A commit failure after successful delivery can leave an unusable message. A shared process-local rate bucket limits issuance and redemption. Never persist invitation links in telemetry. No automatic scanner GET can consume one.

Uploads are private immutable local objects with committed metadata. Replacing a file switches metadata first. PostgreSQL cannot undo a filesystem write. Keep both candidates on ambiguous commit and use offline reconciliation. An eventual production adapter needs private S3-compatible objects, narrowly scoped credentials, quarantine, malware scanning, moderation, delivery on an isolated origin, retention, coordinated backups and restore drills. Current parsing does not certify safety.

## Phase 2E · Specialize the program within the event

Keep identity, access, moderation and scheduling separate. A profile is a catalog entry submitted by an authorized institution organizer. It has no credentials. A platform reviewer controls publication of the profile. Booking that profile grants no global editing rights. The event stores the billed name, slug and genre labels for review. Live biographies and portraits stay on the independently moderated profile. Losing verification hides public billing, and the event cannot be published with an unverified active artist.

Use the existing draft lock, audit and content hash for lineup, stage, performance and domain configuration changes. A second clock for a set would require synchronizing two mutable intervals. Instead, multiple performers reference one schedule. The event lock protects its stages. An additional artist row lock serializes reservations between institutions. Direct database writers must follow this protocol. The existing GiST exclusion covers exclusive physical venue use.

Keep category, genre and program type distinct. A cultural festival may include a House DJ, a dance crew and a debate. Multiple categories aid browsing. Genres describe artist styles. A single selected program template supplies structured information for review. Separate child events can select different templates. This avoids participant, scoring, election, ticketing and payment systems.

## Phase 3 decisions

The explicit Phase 3 request supersedes earlier phase-only scope and the shared acceptance project name. Keep FastAPI and PostgreSQL. Derive related search text during reads so archived artists and hidden ancestors cannot survive in a separate index. Use bounded offset paging and deterministic tie-breaking. Use consent-based venue distance and host city because the schema has no venue city. Use voluntary preferences, a small topic allowlist and thresholded save activity. Do not introduce location history, paid rankings or external search services. See [search](search-architecture.md) and [recommendations](recommendation-engine.md).

The acceptance runner now uses a fresh project name, standalone test Compose, independent databases, per-project volumes and isolated artifacts. It never deletes named volumes. This trades disk accumulation for preserving existing preview and development data.
