# Database design

All entity identifiers are UUIDs. Entity timestamps are timezone-aware `created_at` and `updated_at`, with server-side creation defaults. Tokens add timezone-aware expiry and consumption timestamps. Junction tables use composite primary keys. No soft deletion is used: account deactivation preserves referential integrity without hiding membership history.

## users

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| first_name | `Mapped[str]`; `mapped_column(String(80))` |
| last_name | `Mapped[str]`; `mapped_column(String(80))` |
| email | `Mapped[str]`; `mapped_column(String(254), unique=True)` |
| phone | `Mapped[str | None]`; `mapped_column(String(30))` |
| password_hash | `Mapped[str | None]`; `mapped_column(Text)` |
| date_of_birth | `Mapped[date | None]`; `inferred SQL type` |
| avatar_url | `Mapped[str | None]`; `mapped_column(Text)` |
| status | `Mapped[str]`; `mapped_column(String(20), default='active')` |
| email_verified_at | `Mapped[datetime | None]`; `mapped_column(DateTime(timezone=True))` |
| last_login_at | `Mapped[datetime | None]`; `mapped_column(DateTime(timezone=True))` |

## student_profiles

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| user_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('users.id'), unique=True)` |
| education_level | `Mapped[str | None]`; `mapped_column(String(80))` |

## student_enrollments

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| membership_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('institution_memberships.id'), unique=True)` |
| student_number | `Mapped[str | None]`; `mapped_column(String(80))` |
| grade | `Mapped[str | None]`; `mapped_column(String(80))` |
| section | `Mapped[str | None]`; `mapped_column(String(80))` |
| department | `Mapped[str | None]`; `mapped_column(String(120))` |
| course | `Mapped[str | None]`; `mapped_column(String(120))` |
| academic_year | `Mapped[str | None]`; `mapped_column(String(30))` |
| graduation_year | `Mapped[int | None]`; `inferred SQL type` |

## institutions

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| name | `Mapped[str]`; `mapped_column(String(160))` |
| slug | `Mapped[str]`; `mapped_column(String(180), unique=True)` |
| institution_type | `Mapped[str]`; `mapped_column(String(20))` |
| description | `Mapped[str | None]`; `mapped_column(Text)` |
| email | `Mapped[str | None]`; `mapped_column(String(254))` |
| phone | `Mapped[str | None]`; `mapped_column(String(30))` |
| website_url | `Mapped[str | None]`; `mapped_column(Text)` |
| logo_url | `Mapped[str | None]`; `mapped_column(Text)` |
| address | `Mapped[str | None]`; `mapped_column(Text)` |
| city | `Mapped[str | None]`; `mapped_column(String(100))` |
| state | `Mapped[str | None]`; `mapped_column(String(100))` |
| postal_code | `Mapped[str | None]`; `mapped_column(String(20))` |
| verification_status | `Mapped[str]`; `mapped_column(String(20), default='pending')` |

## institution_memberships

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| user_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('users.id'), index=True)` |
| institution_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('institutions.id'), index=True)` |
| status | `Mapped[str]`; `mapped_column(String(20), default='pending')` |

## verification_requests

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| institution_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('institutions.id'), unique=True)` |
| requested_by | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('users.id'))` |
| status | `Mapped[str]`; `mapped_column(String(20), default='pending')` |

## roles

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| name | `Mapped[str]`; `mapped_column(String(40), unique=True)` |

## permissions

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| name | `Mapped[str]`; `mapped_column(String(80), unique=True)` |

## role_permissions

| Column | Python / database mapping |
|---|---|
| role_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('roles.id'), primary_key=True)` |
| permission_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('permissions.id'), primary_key=True)` |

## membership_roles

| Column | Python / database mapping |
|---|---|
| membership_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('institution_memberships.id'), primary_key=True)` |
| role_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('roles.id'), primary_key=True)` |

## platform_user_roles

| Column | Python / database mapping |
|---|---|
| user_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('users.id'), primary_key=True)` |
| role_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('roles.id'), primary_key=True)` |

## auth_identities

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| user_id | `Mapped[uuid.UUID]`; `mapped_column(ForeignKey('users.id'), index=True)` |
| provider | `Mapped[str]`; `mapped_column(String(30))` |
| subject | `Mapped[str]`; `mapped_column(String(254))` |

## refresh_tokens

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| user_id | UUID FK users.id, indexed |
| token_hash | varchar(64), unique SHA-256 |
| expires_at / consumed_at | TIMESTAMPTZ; consumed_at nullable |
| family_id | `Mapped[uuid.UUID]`; `mapped_column(index=True)` |
| revoked_at | `Mapped[datetime | None]`; `mapped_column(DateTime(timezone=True))` |

## email_verification_tokens

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| user_id | UUID FK users.id, indexed |
| token_hash | varchar(64), unique SHA-256 |
| expires_at / consumed_at | TIMESTAMPTZ; consumed_at nullable |

## password_reset_tokens

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| user_id | UUID FK users.id, indexed |
| token_hash | varchar(64), unique SHA-256 |
| expires_at / consumed_at | TIMESTAMPTZ; consumed_at nullable |

## audit_logs

| Column | Python / database mapping |
|---|---|
| id | UUID primary key |
| created_at / updated_at | TIMESTAMPTZ |
| actor_id | `Mapped[uuid.UUID | None]`; `mapped_column(ForeignKey('users.id'))` |
| action | `Mapped[str]`; `mapped_column(String(100))` |
| resource_id | `Mapped[uuid.UUID | None]`; `inferred SQL type` |

Email is normalized on writes and protected by both a lower-case constraint and a functional unique index. Membership uniqueness is `(user_id,institution_id)`. Enrollment stores only membership_id, preventing inconsistent institution references. Status and institution type fields have database checks. Role assignments require application authorization; privileged roles are never accepted by registration. Cross-table platform versus institution role scope is enforced by API code, so direct database access must remain restricted. Auth identity records bind provider subjects in the configuration-dependent OAuth integration, which remains live-unverified.

Phase 1.1 introduces no schema changes and preserves the initial migration. The isolated test fixture now applies the real revision per test and includes a round-trip plus metadata-drift test; those tests are authored but not executed in the latest session.

## Phase 2A design contract

The baseline is 16 business tables and alembic_version. Revision 0002 adds four tables. See [relationships](erd.md). One event belongs to one approved host. Identity is UUID, and the readable slug is unique within that host. The creator is immutable. Optional venue and parent references include the host so UUID guesses cannot cross tenants. Drafts may omit a venue. Online events cannot specify a physical venue. Meeting secrets have no field in the public model.

Event configuration stores description, summary, rules, format, visibility, dates, capacity, age, guardian flag, registration window and mode, team bounds, version and lifecycle timestamps. Aware timestamps are instants. Registration windows must be ordered and close no later than the start. Team bounds are a pair for team mode only. Individual events cannot set them. Categories form a global tree with a unique slug and a many-to-many bridge. Venues carry host-specific names, private address, optional paired coordinates and capacity.

### Normalization review and later work

Keep approval history separate from current state in 2B, keyed by request ID with at most one pending request per event. Record reviewer, decision time, reasons and submitted version. Use a membership join for additional organizers in 2C. No second copy of the creator, role names or user profiles. Sessions hold event-relative intervals and optional venue overrides. Eligibility rows will encode school/college, class and department alternatives. Keep institution allowlists as foreign keys, with age and consent configured once on events. Media rows will reference opaque storage keys and metadata. Invitations will bind recipients, expiry and a digest. No registration records.

A child will require a visible, published ancestor chain and its own publication. Eligibility will intersect ancestor restrictions with child restrictions. Visibility alone never confers eligibility. During 2A the API exposes management drafts only, with no child authoring or public event delivery. Production exposure stays closed pending child-safety review.

### Index and migration considerations

The host/start/id and creator/start/id B-trees serve ordered host and owner pages. Status/start/id supports lifecycle filters. The junction primary key serves event-to-category lookups and the reverse index serves exact category filtering. Parent and venue indexes support relationship checks. The category parent index supports browsing children. The host/name venue constraint handles host listing. Low-cardinality visibility and unbounded descriptions have no dedicated indexes. Every additional index increases insert cost, storage and vacuum work. Inspect real workload plans before adding more.

Revision 0002 freezes DDL in Alembic. Its seed uses unique names or slugs and conflict-safe inserts. Downgrade removes event data, tree functions and new permissions. It is destructive and is exercised only on disposable test databases. The tests include a populated 0001 → 0002 → 0001 round trip. Do not use downgrade as a production data rollback strategy.

## Phase 2B · revision 0003

The [approval migration](../backend/alembic/versions/0003_approval_history.py) adds one table, bringing the total to 21 application tables plus alembic_version. Each request has a UUID key, an event FK, requester and nullable reviewer FKs, the submitted integer version, a content digest, a pending/approved/rejected status, optional remarks, a required rejection reason on rejection, and timezone-aware submission and decision times. Submission creates the row, so submitted_at is also the creation timestamp.

A unique (event_id, event_version) key identifies the attempt and supports newest-first history within one event. The partial unique index on event_id where status is pending rules out two pending attempts even with different versions. CHECK constraints tie the reviewer and time to a decided status and prohibit the submitter from reviewing. The creator check depends on another table and lives in the service. The existing events row stores current lifecycle state and the existing audit log stores actor/action/resource. Neither substitutes for attempt history.

The migration does not fabricate decisions for existing rows. Version 0002 drafts, category links, institutions and accounts survive upgrade. Rolling back 0003 drops approval history. Only use a disposable test database for downgrade exercises.

## Phase 2C · Physical schema

The migrated database grew from 21 to 27 application tables. PostgreSQL also lists alembic_version. The [mapped classes](../backend/app/modules/events/configuration.py) use UUID references and the existing Entity convention for surrogate ID, created_at and updated_at. All timestamps are TIMESTAMPTZ. Eligibility and the institution junction use their natural keys instead. The migration files freeze SQL independently of live ORM definitions.

| Revision and relation | Columns and invariants | Access path and trade-off |
|---|---|---|
| [0004](../backend/alembic/versions/0004_agenda.py) event_organizers | event_id, membership_id and assigned_by reference events, institution_memberships and users. organizer_role is lead, coordinator, schedule or media. created_at is assignment time. A null revoked_at indicates a current grant. | Unique partial event/member index prevents duplicate current grants. Individual FK indexes support event history and looking up a member's tasks. |
| 0004 event_schedules | event_id, optional venue_id, title, description, schedule_type, meeting_url, capacity, start_at, end_at, exclusive_venue_use, display_order and status. Physical/hybrid require a venue. Online has no venue. Bounds must increase, order is nonnegative and supplied capacity positive. | The agenda index begins with event and start. Venue has a separate index. The partial GiST exclusion index costs extra writes and space to enforce concurrent allocation. |
| [0005](../backend/alembic/versions/0005_access.py) event_eligibility | event_id is PK and FK. criteria is an object of validated arrays and membership flags in JSONB. restricted controls explicit institution selection. A missing row means no additional restrictions. | Evaluation reads one PK at a time. There is no need for an inverted index. Age, team size, registration configuration and guardian flag stay on events. |
| 0005 event_allowed_institutions | Composite PK of event_id and institution_id with both FKs. The service requires approved institutions and rejects duplicate entries. | The PK supports event reads. A reverse index supports institution lookups. |
| 0005 event_invitations | event_id, invited_by, invited_user_id, unique token_hash, expires_at, accepted_at and revoked_at. Checks enforce issuance before expiry, acceptance within the window and revocation after issuance or acceptance. | The partial unique pair admits one unrevoked row. Reissue retires an expired row first. No volatile clock expression in the index. Recipient index supports identity checks. |
| [0006](../backend/alembic/versions/0006_media.py) event_media | event_id, uploaded_by, media_type, unique storage_key, content_type, checksum, size_bytes, display_order. Checks bound sizes to 1–5242880 bytes and require fixed hex keys and SHA-256. Original filenames are discarded. | Event/order index supports rendering. Restrictive FK forces explicit media removal before draft deletion. The remaining five tables cascade on event deletion. Approval history retains its existing deletion restriction. |

The application checks cross-table dates, venue scope, membership and capacity under locks. Existing composite event FKs and hierarchy triggers continue enforcing tree invariants. Only exclusive allocation conflicts require btree_gist. Downgrade removes new data and the release trigger. Use disposable databases only. The 2B hashes for roots with no advanced configuration remain valid.

## Phase 2E · Approved programs

Revision 0007 adds the reusable catalog. Revision 0008 adds the event-specific relationships. The schema moves from 27 to 33 application tables plus alembic_version. Both revisions use the current PostgreSQL installation. No new extension is needed. The existing btree_gist venue exclusion remains in effect.

| Relation | Identity, fields and ownership | Invariant and access path |
|---|---|---|
| artists | UUID, name, slug, artist_type, biography, institution_id, created_by, status, version, optional storage_key, checksum and content_type | Unique slug and object key. Exact repeated submissions by one creator at one host with the same name and type conflict. The institution index supports management. The status, type and name index helps filtered reads. Substring search may still scan. |
| genres | UUID, name, slug, parent_genre_id, active, version | Unique name and slug. Parent is immutable through PATCH. A new child can point only at an existing genre. |
| artist_genres | artist_id and genre_id | Composite primary key, reverse index for genre lookup |
| event_artists | UUID, event_id, artist_id, assigned_by, billing_role, billing_order, announcement_status, snapshot | One billing per artist per event. Multiple headliners allowed. Order ties use UUID. Reverse artist index supports appearance search. |
| stages | UUID, event_id, venue_id, name, capacity, display_order | Unique name per event. Positive optional capacity is bounded by venue capacity where specified. Venue index supports protected venue updates. |
| artist_performances | UUID, event_id, event_artist_id, schedule_id, optional stage_id, performance_type | Unique schedule and billing. Three composite foreign keys enforce a common event. Stage and billing indexes support conflict checks. |

All six except the pure junction use Entity with UUID and timezone-aware creation and update timestamps. The additional unique pairs on schedules, billings and stages supply PostgreSQL composite foreign key targets. The extra index writes buy protection against cross-event joins even in direct SQL. Performance times remain exclusively in event_schedules. Events gain program_config JSONB with an empty default. The API validates the selected shape before storing it. There is no general-purpose JSON patch route.

A downgrade removes dependent performances before stages and billings. It removes the program column and catalog and therefore loses new configuration. Only experiment on a disposable database. The 0007 downgrade retains referenced seed categories. Before any real rollback, preserve the database and private files together. Reconciliation includes artist keys.

## Discovery revision 0009

The [migration](../backend/alembic/versions/0009_discovery.py) adds four private tables, moving the application schema from 33 to 37 tables plus Alembic tracking. Saved events and artist and institution follows use a UUID pair as the primary key and a reverse target/time index. A user interest has a generated UUID, a user ID, and exactly one category ID or limited topic. Separate unique constraints reject duplicate categories and topics per user. All edges have timezone-aware creation timestamps and cascade on foreign key deletion. Deactivation and cancellation do not themselves erase edges. Read-time visibility controls exposure.

PostgreSQL pg_trgm and two partial GIN indexes support search. Downgrade removes only this revision's tables and indexes and leaves the extension in place. See [search architecture](search-architecture.md). Table counts are based on metadata pending a PostgreSQL migration run.
