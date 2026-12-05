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
