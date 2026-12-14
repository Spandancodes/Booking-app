# Architecture decisions for Phase 2A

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
