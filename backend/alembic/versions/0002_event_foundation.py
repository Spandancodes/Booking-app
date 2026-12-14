"""Host-scoped event drafts, physical venues, taxonomy and permission grants."""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"

CATEGORIES = (
    ("Model United Nations", "model-united-nations"),
    ("Debates", "debates"),
    ("Technology festivals", "technology-festivals"),
    ("Cultural festivals", "cultural-festivals"),
    ("Music and DJ events", "music-and-dj-events"),
    ("Field trips and excursions", "field-trips-and-excursions"),
    ("Hackathons", "hackathons"),
    ("Workshops", "workshops"),
    ("Seminars", "seminars"),
    ("Marathons", "marathons"),
    ("Sports tournaments", "sports-tournaments"),
    ("Athletics", "athletics"),
    ("Esports", "esports"),
    ("Academic competitions", "academic-competitions"),
    ("Arts and creativity", "arts-and-creativity"),
    ("Career events", "career-events"),
    ("Community initiatives", "community-initiatives"),
)
GRANTS = {
    "events.create": ("organizer", "institution_admin"),
    "events.edit": ("organizer", "institution_admin"),
    "events.approve": ("institution_admin",),
    "events.publish": ("organizer", "institution_admin"),
    "events.cancel": ("organizer", "institution_admin"),
    "events.assign": ("institution_admin",),
    "venues.manage": ("institution_admin",),
    "categories.manage": ("platform_admin",),
}


def seed(connection):
    connection.execute(
        sa.text("""
        INSERT INTO categories(id, name, slug) VALUES (gen_random_uuid(), :name, :slug)
        ON CONFLICT (slug) DO NOTHING
    """),
        [{"name": name, "slug": slug} for name, slug in CATEGORIES],
    )
    for permission, roles in GRANTS.items():
        connection.execute(
            sa.text("""
            INSERT INTO permissions(id, name) VALUES (gen_random_uuid(), :permission)
            ON CONFLICT (name) DO NOTHING
        """),
            {"permission": permission},
        )
        for role in roles:
            connection.execute(
                sa.text("""
                INSERT INTO role_permissions(role_id,permission_id)
                SELECT r.id,p.id FROM roles r CROSS JOIN permissions p
                WHERE r.name=:role AND p.name=:permission
                ON CONFLICT DO NOTHING
            """),
                {"role": role, "permission": permission},
            )


def upgrade():
    # Frozen DDL deliberately independent of the application's future metadata.
    op.execute("""CREATE TABLE categories (
    name VARCHAR(120) NOT NULL,
    slug VARCHAR(180) NOT NULL,
    parent_id UUID,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK (btrim(name) <> '' AND slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    CHECK (id <> parent_id),
    UNIQUE (name),
    UNIQUE (slug),
    FOREIGN KEY(parent_id) REFERENCES categories (id)
)""")
    op.execute("""CREATE INDEX ix_categories_parent_id ON categories (parent_id)""")
    op.execute("""CREATE TABLE venues (
    institution_id UUID NOT NULL,
    name VARCHAR(160) NOT NULL,
    address VARCHAR(500),
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    capacity INTEGER,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (institution_id, id),
    UNIQUE (institution_id, name),
    CHECK (btrim(name) <> '' AND capacity > 0),
    CHECK ((latitude IS NULL) = (longitude IS NULL)),
    CHECK (latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180),
    FOREIGN KEY(institution_id) REFERENCES institutions (id)
)""")
    op.execute("""CREATE TABLE events (
    institution_id UUID NOT NULL,
    created_by UUID NOT NULL,
    parent_event_id UUID,
    venue_id UUID,
    title VARCHAR(180) NOT NULL,
    slug VARCHAR(180) NOT NULL,
    description TEXT,
    short_description VARCHAR(300),
    rules TEXT,
    event_format VARCHAR(16) DEFAULT 'physical' NOT NULL,
    visibility VARCHAR(24) DEFAULT 'private' NOT NULL,
    status VARCHAR(24) DEFAULT 'draft' NOT NULL,
    start_at TIMESTAMP WITH TIME ZONE NOT NULL,
    end_at TIMESTAMP WITH TIME ZONE NOT NULL,
    registration_opens_at TIMESTAMP WITH TIME ZONE,
    registration_closes_at TIMESTAMP WITH TIME ZONE,
    capacity INTEGER,
    minimum_age INTEGER,
    maximum_age INTEGER,
    registration_mode VARCHAR(16) DEFAULT 'individual' NOT NULL,
    minimum_team_size INTEGER,
    maximum_team_size INTEGER,
    guardian_consent_required BOOLEAN DEFAULT false NOT NULL,
    published_at TIMESTAMP WITH TIME ZONE,
    cancelled_at TIMESTAMP WITH TIME ZONE,
    cancellation_reason TEXT,
    version INTEGER DEFAULT 1 NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (institution_id, slug),
    UNIQUE (institution_id, id),
    FOREIGN KEY(institution_id, venue_id) REFERENCES venues (institution_id, id),
    FOREIGN KEY(institution_id, parent_event_id) REFERENCES events (institution_id, id),
    CHECK (parent_event_id <> id AND version > 0),
    CHECK (btrim(title) <> '' AND slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    CHECK (event_format IN ('physical','online','hybrid') AND (event_format <> 'online' OR venue_id IS NULL)),
    CHECK (visibility IN ('public','institution_only','private','invitation_only')),
    CHECK (status IN ('draft','pending_approval','approved','rejected','published','cancelled','completed')),
    CHECK (status NOT IN ('published','completed') OR published_at IS NOT NULL),
    CHECK ((status = 'cancelled') = (cancelled_at IS NOT NULL) AND (status = 'cancelled') = (cancellation_reason IS NOT NULL) AND btrim(cancellation_reason) <> ''),
    CHECK (start_at < end_at AND capacity > 0),
    CHECK (registration_opens_at IS NULL OR (registration_closes_at IS NOT NULL AND registration_opens_at < registration_closes_at)),
    CHECK (registration_closes_at <= start_at),
    CHECK (minimum_age BETWEEN 0 AND 120 AND maximum_age BETWEEN 0 AND 120 AND minimum_age <= maximum_age),
    CHECK ((registration_mode = 'individual' AND minimum_team_size IS NULL AND maximum_team_size IS NULL)
          OR (registration_mode = 'team' AND minimum_team_size IS NOT NULL AND maximum_team_size IS NOT NULL
          AND minimum_team_size >= 2 AND maximum_team_size >= minimum_team_size AND (capacity IS NULL OR maximum_team_size <= capacity))),
    FOREIGN KEY(institution_id) REFERENCES institutions (id),
    FOREIGN KEY(created_by) REFERENCES users (id)
)""")
    op.execute(
        """CREATE INDEX ix_events_host_start ON events (institution_id, start_at, id)"""
    )
    op.execute(
        """CREATE INDEX ix_events_owner_start ON events (created_by, start_at, id)"""
    )
    op.execute("""CREATE INDEX ix_events_parent ON events (parent_event_id)""")
    op.execute(
        """CREATE INDEX ix_events_status_start ON events (status, start_at, id)"""
    )
    op.execute("""CREATE INDEX ix_events_venue ON events (venue_id)""")
    op.execute("""CREATE TABLE event_categories (
    event_id UUID NOT NULL,
    category_id UUID NOT NULL,
    PRIMARY KEY (event_id, category_id),
    FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE CASCADE,
    FOREIGN KEY(category_id) REFERENCES categories (id)
)""")
    op.execute(
        """CREATE INDEX ix_event_categories_reverse ON event_categories (category_id, event_id)"""
    )
    # Serialize tree changes only. UNION also terminates for a corrupt existing loop.
    op.execute("""
    CREATE FUNCTION check_category_tree() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF NEW.parent_id IS NULL THEN RETURN NEW; END IF;
      PERFORM pg_advisory_xact_lock(208001);
      IF EXISTS (
        WITH RECURSIVE ancestors(id) AS (
          SELECT NEW.parent_id UNION
          SELECT c.parent_id FROM categories c JOIN ancestors a ON c.id=a.id
        ) SELECT FROM ancestors WHERE id=NEW.id
      ) THEN RAISE EXCEPTION 'Category cycle' USING ERRCODE='23514'; END IF;
      RETURN NEW;
    END $$""")
    op.execute("""CREATE TRIGGER category_tree AFTER INSERT OR UPDATE OF parent_id ON categories
                  FOR EACH ROW EXECUTE FUNCTION check_category_tree()""")
    op.execute("""
    CREATE FUNCTION check_event_tree() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP = 'INSERT' AND NEW.parent_event_id IS NULL THEN RETURN NEW; END IF;
      PERFORM pg_advisory_xact_lock(208002, hashtext(CAST(NEW.institution_id AS text)));
      IF EXISTS (
        WITH RECURSIVE ancestors(id) AS (
          SELECT NEW.parent_event_id UNION
          SELECT e.parent_event_id FROM events e JOIN ancestors a ON e.id=a.id
        ) SELECT FROM ancestors WHERE id=NEW.id
      ) THEN RAISE EXCEPTION 'Event cycle' USING ERRCODE='23514'; END IF;
      IF EXISTS (
        SELECT FROM events p JOIN events c ON p.id=c.parent_event_id
        WHERE (p.id=NEW.id OR c.id=NEW.id)
          AND (c.start_at < p.start_at OR c.end_at > p.end_at)
      ) THEN RAISE EXCEPTION 'Child outside parent interval' USING ERRCODE='23514'; END IF;
      RETURN NEW;
    END $$""")
    op.execute("""CREATE TRIGGER event_tree AFTER INSERT OR UPDATE OF parent_event_id,start_at,end_at
                  ON events FOR EACH ROW EXECUTE FUNCTION check_event_tree()""")
    seed(op.get_bind())


def downgrade():
    for table in ("event_categories", "events", "venues", "categories"):
        op.drop_table(table)
    op.execute("DROP FUNCTION check_category_tree()")
    op.execute("DROP FUNCTION check_event_tree()")
    for name in GRANTS:
        params = {"name": name}
        op.get_bind().execute(
            sa.text("""
            DELETE FROM role_permissions WHERE permission_id IN
              (SELECT id FROM permissions WHERE name=:name)
        """),
            params,
        )
        op.get_bind().execute(
            sa.text("DELETE FROM permissions WHERE name=:name"), params
        )
