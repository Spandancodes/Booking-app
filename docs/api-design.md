# API contracts

Base prefix `/api/v1`; cookies authenticate protected requests. OpenAPI `/docs` provides request schemas. Successful list endpoints return arrays with `offset` (default 0) and `limit` (default 20, maximum 100). User membership and session lists are currently unpaginated.

| Method | Path |
|---|---|
| POST | /api/v1/auth/register |
| POST | /api/v1/auth/login |
| POST | /api/v1/auth/refresh |
| POST | /api/v1/auth/logout |
| POST | /api/v1/auth/verify-email |
| POST | /api/v1/auth/resend-verification |
| POST | /api/v1/auth/forgot-password |
| POST | /api/v1/auth/reset-password |
| GET | /api/v1/auth/google |
| GET | /api/v1/auth/google/callback |
| GET | /api/v1/users/me |
| PATCH | /api/v1/users/me |
| POST | /api/v1/users/me/change-password |
| GET | /api/v1/users/me/memberships |
| GET | /api/v1/users/me/sessions |
| DELETE | /api/v1/users/me/sessions/{id} |
| POST | /api/v1/users/me/deactivate |
| GET | /api/v1/institutions |
| GET | /api/v1/institutions/{id} |
| POST | /api/v1/institutions |
| PATCH | /api/v1/institutions/{id} |
| POST | /api/v1/institutions/{id}/join |
| GET | /api/v1/institutions/{id}/members |
| POST | /api/v1/memberships/{id}/approve |
| POST | /api/v1/memberships/{id}/reject |
| POST | /api/v1/memberships/{id}/roles |
| GET | /api/v1/admin/verification-requests |
| POST | /api/v1/admin/verification-requests/{id}/approve |
| POST | /api/v1/admin/verification-requests/{id}/reject |

Health: GET `/health` checks the process; GET `/ready` checks PostgreSQL and migration version table.

Errors: `{"error":{"code":"request_error","message":"Permission denied"}}`. Validation returns 422 without echoing submitted secrets; conflicts return 409; unauthenticated requests return 401; denied access returns 403. Registration and email requests return 202 with generic messages. Institution and membership creation return 201.

Register: `{first_name,last_name,email,password}`. Login: `{email,password}`. Verification: `{token}`. Reset: `{token,password}`. Profile patch: `{first_name,last_name,phone}`. Password change: `{current_password,password}`. Institution registration: `{name,slug,institution_type,...optional contact/address fields}`. Join: `{education_level,student_number?,grade?,section?,department?,course?,academic_year?,graduation_year?}`. Role assignment: `{roles:["student","organizer",...]}` replaces institution roles; platform_admin is forbidden. PATCH institution currently requires the complete institution input. Empty POST actions need no JSON body.

Public institution lists include only approved institutions. Member lists omit contact information and academic records. Only the current user can read their sessions. Institution administrators must hold an active permission-bearing membership in the target institution. Platform administrators review institution verification requests.

Phase 1.1: registration remains generic 202 even for concurrent duplicate emails. SMTP failure returns generic 503 and rolls back registration. Authenticated mutations require CSRF; foreign Origin or cross-site Fetch Metadata is rejected with 403. Success responses are sent after the function-scoped database transaction finishes. See [acceptance report](phase-1-acceptance.md).
