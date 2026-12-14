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
