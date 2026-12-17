# Entity relationships

```mermaid
erDiagram
 users ||--o{ institution_memberships : joins
 institutions ||--o{ institution_memberships : contains
 institution_memberships ||--o{ membership_roles : receives
 roles ||--o{ membership_roles : scopes
 roles ||--o{ role_permissions : grants
 permissions ||--o{ role_permissions : defines
 users ||--o{ platform_user_roles : receives
 roles ||--o{ platform_user_roles : grants
 users ||--o| student_profiles : has
 institution_memberships ||--o| student_enrollments : contains
 users ||--o{ auth_identities : identifies
 users ||--o{ refresh_tokens : authenticates
 users ||--o{ email_verification_tokens : verifies
 users ||--o{ password_reset_tokens : resets
 users ||--o{ verification_requests : submits
 institutions ||--o| verification_requests : reviewed
 users ||--o{ audit_logs : acts
```

## Phase 2A physical extension (revision 0002)

```mermaid
erDiagram
 institutions ||--o{ venues : owns
 institutions ||--o{ events : hosts
 users ||--o{ events : creates
 venues o|--o{ events : hosts
 events o|--o{ events : contains
 categories o|--o{ categories : groups
 events ||--o{ event_categories : classified
 categories ||--o{ event_categories : labels
 events {
   uuid id PK
   uuid institution_id FK
   uuid created_by FK
   uuid parent_event_id FK
   uuid venue_id FK
   string slug
   string status
   int version
 }
 event_categories {
   uuid event_id PK,FK
   uuid category_id PK,FK
 }
```

Membership and role joins determine live authority. A creator reference records provenance. Audit records use the existing polymorphic resource_id.

## Phase 2B physical extension (revision 0003)

```mermaid
erDiagram
    events ||--o{ event_approval_requests : receives
    users ||--o{ event_approval_requests : submits
    users o|--o{ event_approval_requests : reviews
    event_approval_requests {
        uuid id PK
        uuid event_id FK
        uuid requested_by FK
        uuid reviewed_by FK
        int event_version
        string content_hash
        string status
        string remarks
        string rejection_reason
        timestamptz submitted_at
        timestamptz reviewed_at
    }
```

One pending row per event. Past attempts stay attached to the original event.

## Phase 2C physical extensions (0004–0006)

```mermaid
erDiagram
 events ||--o{ event_organizers : assigns
 institution_memberships ||--o{ event_organizers : represents
 events ||--o{ event_schedules : sessions
 venues o|--o{ event_schedules : location
 events ||--o| event_eligibility : rules
 events ||--o{ event_allowed_institutions : permits
 institutions ||--o{ event_allowed_institutions : eligible
 events ||--o{ event_media : references
 events ||--o{ event_invitations : offers
 users ||--o{ event_invitations : receives
 users ||--o{ event_invitations : issues
 users ||--o{ event_media : uploads
 users ||--o{ event_organizers : delegates
```

The parent relationship is still events.parent_event_id within the same institution. Access and participation walk the chain independently. Approval binds each event to its own configuration. See [the column dictionary](database-design.md#phase-2c--physical-schema) for constraints and index choices.

## Phase 2E · One schedule for a shared set

```mermaid
erDiagram
    institutions ||--o{ artists : sponsors
    users ||--o{ artists : submits
    genres o|--o{ genres : groups
    artists ||--o{ artist_genres : plays
    genres ||--o{ artist_genres : describes
    artists ||--o{ event_artists : billed
    events ||--o{ event_artists : features
    events ||--o{ stages : contains
    venues ||--o{ stages : houses
    events ||--o{ event_schedules : owns
    venues o|--o{ event_schedules : hosts
    event_artists ||--o{ artist_performances : appears
    stages o|--o{ artist_performances : presents
    event_schedules ||--o{ artist_performances : times
    events ||--o{ event_approval_requests : reviewed
    events ||--o{ event_categories : classified
    categories ||--o{ event_categories : includes
```

The role of event_id on artist_performances is to prove that all three references agree. A shared slot has one row per billed performer. A child festival event owns its own stages and timetable. Moving a resource across events requires a new authorized allocation.

## Discovery relationships at 0009

```mermaid
erDiagram
 users ||--o{ saved_events : saves
 events ||--o{ saved_events : receives
 users ||--o{ artist_followers : follows
 artists ||--o{ artist_followers : receives
 users ||--o{ institution_followers : follows
 institutions ||--o{ institution_followers : receives
 users ||--o{ user_interests : chooses
 categories o|--o{ user_interests : classifies
```

A topic interest has no category link. The database enforces exactly one of category or curated topic. There is no follower directory or historical search table.
