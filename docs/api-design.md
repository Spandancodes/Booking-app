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

## Phase 2B lifecycle and discovery

Keep the protected 2A event routes. Each POST below uses the existing session and CSRF protections and returns an updated management event. Send the positive integer version currently displayed in the editor or review. A successful transition increments it. Unknown properties are forbidden.

| POST relative to /api/v1/events/{id} | From → to | Permission and body beyond version |
|---|---|---|
| /submit | draft → pending_approval | events.edit |
| /approve | pending_approval → approved | Independent events.approve reviewer, optional remarks |
| /reject | pending_approval → rejected | Independent events.approve reviewer, rejection_reason required, remarks optional |
| /revise | rejected, approved or published → draft | events.edit, withdraws publication |
| /publish | approved → published | events.publish plus matching reviewed version and content |
| /cancel | approved or published → cancelled | events.cancel and cancellation_reason |
| /complete | published → completed | institution.manage after end |

A decision body can be `{"version":2,"rejection_reason":"Confirm room capacity"}` for a rejection. Reasons and remarks allow up to 2,000 characters. Submit and publish require descriptions, a category, a future start and a physical venue for physical or hybrid events. Reviewers cannot review their own submissions or creations. A stale write or invalid transition returns 409. Refresh and inspect the new state before another action. Missing required information returns 422. A caller outside management scope gets 404 for a specific private resource. A denied command in scope gets 403. PATCH cannot change state.

| GET relative to /api/v1 | Response |
|---|---|
| /users/me/organized-events | Creator-scoped alias of /events/mine with existing filters |
| /users/me/event-hosts | Approved creator hosts, or reviewer hosts with review=true |
| /institutions/{id}/event-approvals | Authorized pending queue, oldest submissions first |
| /events/{id}/workspace | Managed event, institution name, category labels, private venue details and permitted actions |
| /events/{id}/approval-history | Most recent attempts first with versions, status, timing and feedback |
| /public/events | Public projection with category_id, institution_id, starts_from, starts_before, offset and limit |
| /public/events/{key} | Same public projection for a single canonical key |

Public keys combine the host-local slug, a hyphen and the event UUID. This disambiguates coincident slugs without revealing host membership. Public routes reject undeclared list filters and do not accept a visibility or status override. Only the venue name is disclosed. They omit creator IDs, private addresses, decision text and audit data. Cancellation removes the listing and detail. The [visibility policy](architecture-decisions.md) documents production and child-event restrictions.

## Phase 2C HTTP contract

All paths use the existing /api/v1 prefix. Below, E denotes /events/{event_id}. Management routes require a verified account, host scope and the relevant capability. Cookie mutations retain CSRF protection. GET lists accept the usual offset and limit unless noted. Creates return 201, other successful operations return 200 including deletes. A scoped miss returns 404, denied grants 403, invalid content 422 and version or booking conflicts 409. Inspect the current configuration after a conflict before resubmitting. PATCH session bodies contain all session fields.

| Operation | Path | Details |
|---|---|---|
| GET | E/configuration, /users/me/assigned-events | Current event version, status, dates, permitted sections and scoped room names, or a paged list of delegated events |
| GET, POST | E/sub-events | Authorized direct children. EventInput creates an independent draft. Parent identity comes from the path only. |
| GET, POST | E/schedules | Session list or Slot with version. Use ISO timestamps with offsets. |
| PATCH, DELETE | E/schedules/{item} | Full replacement including version, or version query on delete |
| GET | E/candidates?q=… | Assignment administrators only. At least two characters. Up to 25 active member names and membership IDs. |
| GET, POST | E/organizers | Assignment history or membership_id and organizer_role |
| PATCH, DELETE | E/organizers/{item} | Change organizer_role or revoke |
| GET, PUT | E/eligibility, E/allowed-institutions | Read combined policy or replace one part with version. Criteria arrays are levels, grades, departments, courses, years. Flags are active and verified. Institution body uses restricted and institutions. |
| GET | E/eligibility/me | Visibility-checked signed-in evaluation returns only outcome and reasons |
| GET, POST | E/media | Metadata or multipart file part named file. Query parameters kind, version and optional replace UUID. |
| GET, PATCH, DELETE | E/media/{item} | Managed bytes, body with version and display_order, or version query on delete |
| GET, POST | E/invitations | Private metadata or verified recipient email and optional hours from 1 to 168, default 48 |
| POST | E/invitations/{item}/revoke, /invitations/accept | Revoke without body or submit token in authenticated JSON. Successful acceptance returns event_id. |
| GET | E/audience, E/audience/media/{item} | Authenticated program and bytes after all ancestor checks |
| GET | /public/events/{event_id}/program, /public/events/{event_id}/media/{item} | Public program and private-store downloads. Program embeds at most 100 visible direct children and no meeting links. |

The existing slug-plus-UUID detail API and discovery listing now include eligible visible descendants. Visibility authorizes reading. Participation checks never create a registration. A child cannot expand an ancestor's audience. Private visibility excludes all audience routes. Institution-only requires an active host membership. Invitation-only requires a current accepted invitation bound to the signed-in identity at each such level. Production audience access, invitations and uploads stay closed.

## Phase 2E routes under /api/v1

| Route | HTTP operations | Access and payload |
|---|---|---|
| /artists | GET, POST | Search verified profiles with q, genre_id, artist_type, limit and offset. Creation takes institution_id, name, artist_type, biography and genre_ids. Requires events.create. |
| /artists/{id}, /artists/by-slug/{slug} | GET | Verified public projection. The ID route also accepts creator PATCH with the current version and full profile fields. |
| /artists/{id}/genres | PUT | Creator replaces the set with genre_ids and version. |
| /artists/{id}/image | POST, GET | Creator supplies version in query and file in multipart body. GET requires public verification. |
| /admin/artists, /admin/artists/{id}/image | GET | Platform review queue and private preview |
| /users/me/artists | GET | Creator profiles for an authorized institution_id. Management pages use offset in blocks of 100. |
| /artists/{id}/review | POST | Independent platform reviewer sends status and version. Archived profiles are terminal. |
| /artists/{id}/events, /artists/{id}/performances | GET | Paginated upcoming appearances. Both paths return one row per upcoming set or the announced event date when no set exists. |
| /genres, /genres/{id} | GET and POST collection, PATCH item | Active directory. Platform administrators may add, rename or deactivate. |
| /events/{id}/program | GET, PUT | Manager workspace includes material data and form field definitions. PUT accepts version, kind, audience and details. |
| /events/{id}/artists | GET, POST | Billing requires artist_id, billing_role, billing_order, announcement_status and draft version. |
| /events/{id}/stages | GET, POST | Name, venue_id, optional capacity, display_order and draft version |
| /events/{id}/performances | GET, POST | event_artist_id, schedule_id, optional stage_id, performance_type and draft version |

The last three collections paginate with limit and offset. Append the nested UUID to PATCH with the current draft version and complete editable properties, or DELETE with version in the query. PATCH preserves artist identity. POST returns 201 for new catalog or allocation rows. The server returns 404 for hidden objects, 409 for incompatible versions or reservations and 422 for invalid input. Successful program mutations invalidate event queries. Reload before retrying a stale form.

Public event program and signed audience responses include entertainment.config, lineup and sets. The generic agenda omits performance-linked sessions to avoid disclosing private titles. The artist directory and public event discovery remain disabled in production.

## Discovery API at 0009

All paths below use the existing `/api/v1` prefix. Discovery is disabled in production. Search returns `{items, more}`. Each item includes an approved event key, ID, time range, format, categories, host, venue, participation summary, optional performers and poster ID, distance when requested, saved flag and explanations. Direct details use `/public/events/{key}`.

| Method | Route | Purpose |
|---|---|---|
| GET | /discovery/search | Public browsing |
| GET | /discovery/suggestions | Up to six approved title and key pairs |
| GET | /discovery/institutions | Approved hosts by q, id or offset |
| GET | /categories, /artists, /genres | Existing catalog directories |
| POST | /discovery/nearby | Filter JSON with lat, lon and optional km |
| GET | /discovery/me/search | Verified viewer, includes saved and recommended sorts |
| POST | /discovery/me/nearby | Verified nearby results |
| GET | /discovery/me | Private interests, topics and followed entities |
| PUT | /discovery/me/interests | Replace categories and optional topics atomically |
| DELETE | /discovery/me/preferences | Clear interests and follows, retain saves |
| PUT or DELETE | /discovery/me/{kind}/{id} | Add or remove saved, artists or institutions edge |

Repeat category_ids up to ten times to match any listed category. A separate category_id further restricts the result. Search accepts q, city, category_id, institution_id, genre_id, artist_id, event_format, level, participation, audience, consent, period, zone, start, end, offset and limit. Sort accepts relevance, soon, recent, recommended, featured, trending, distance or saved. Featured means a poster-bearing event by publication date. The UI uses a festival query for its featured collection. See [the filter contract](../backend/app/modules/discovery/filters.py) for exact constraints. Unknown keys and malformed values return 422. Use session cookies and the CSRF header for mutations and nearby POST requests.

The account response adds the server-derived platform_admin flag. Session responses mark current. Membership summaries include institution_name. Authorized member rows include member_name, roles and editable. A write always rechecks authorization.
