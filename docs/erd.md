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

## Planned extensions only (2B and 2C)

```mermaid
erDiagram
 events ||--o{ event_approval_requests : revisions
 users ||--o{ event_approval_requests : reviews
 events ||--o{ event_organizers : assigns
 institution_memberships ||--o{ event_organizers : represents
 events ||--o{ event_schedules : sessions
 venues o|--o{ event_schedules : location
 events ||--o{ event_eligibility : rules
 events ||--o{ event_allowed_institutions : permits
 institutions ||--o{ event_allowed_institutions : eligible
 events ||--o{ event_media : references
 events ||--o{ event_invitations : offers
 users ||--o{ event_invitations : receives
```
