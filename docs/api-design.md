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

## Phase 2A event management

All paths below are relative to `/api/v1`. Lists return arrays with `offset` ≥ 0 and `limit` 1–100 (default 20). Only category reads are anonymous. Other routes require a verified active account. Mutations also use the existing same-origin and CSRF checks. Authentication and role data come from the server.

| Method | Route | Access and effect |
|---|---|---|
| GET | /categories | Global names, slugs, IDs and parent IDs |
| POST | /categories | Platform administrator with categories.manage |
| PUT, DELETE | /categories/{category_id} | Same, references prevent destructive removal |
| GET | /institutions/{institution_id}/venues | Approved host's event creators and platform admins |
| POST | /institutions/{institution_id}/venues | Host venue managers or platform admin |
| PUT, DELETE | /institutions/{institution_id}/venues/{venue_id} | Same, host checked on both IDs |
| POST | /institutions/{institution_id}/events | Host event creator, initial draft version 1 |
| GET | /events | Management scope only. Organizer sees own rows, institution manager sees host rows, platform admin sees approved hosts |
| GET | /events/mine | Intersect management scope with creator ID |
| GET | /events/{event_id} | Single managed event |
| PUT | /events/{event_id} | Full replacement of editable draft fields with current version |
| DELETE | /events/{event_id}?version=1 | Remove current draft and category links, retain audit history |

Event list filters are `institution_id`, `category_id` (exact), `visibility`, `status`, `starts_from` inclusive and `starts_before` exclusive. Date filters require offsets. Order is start time then UUID. Details and lists include category IDs, never meeting credentials. A public visibility value on a draft grants no access.

Example creation payload for an authorized organizer

```json
{
  "title": "Campus Arts Day",
  "event_format": "physical",
  "start_at": "2030-05-01T09:00:00+05:30",
  "end_at": "2030-05-01T16:00:00+05:30",
  "visibility": "institution_only",
  "capacity": 40,
  "category_ids": []
}
```

Creation returns 201. Update returns 200 and increments the event version. Delete returns 204. A PUT must send the complete intended configuration plus version. Omitting optional values resets them except slug, which remains stable. Unknown fields including status, creator, host and parent IDs are rejected. Use an explicit unique slug on generated-slug collisions. See [schemas.py](../backend/app/modules/events/schemas.py) and runtime OpenAPI for exact field contracts.

Expect 401 for absent sessions, 403 for denied operations, 404 for inaccessible event IDs, 409 for stale edits, locked lifecycle states or database conflicts, and 422 for invalid configuration. Refresh on version conflict before reapplying edits. No public event, approval, upload, invitation or participation endpoint exists in 2A.
