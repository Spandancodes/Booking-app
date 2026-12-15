from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute("""CREATE TABLE event_organizers (
    event_id UUID NOT NULL,
    membership_id UUID NOT NULL,
    assigned_by UUID NOT NULL,
    organizer_role VARCHAR NOT NULL,
    revoked_at TIMESTAMP WITH TIME ZONE,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK (organizer_role IN ('lead','coordinator','schedule','media')),
    FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE CASCADE,
    FOREIGN KEY(membership_id) REFERENCES institution_memberships (id),
    FOREIGN KEY(assigned_by) REFERENCES users (id)
)""")
    op.execute(
        """CREATE INDEX ix_event_organizers_event_id ON event_organizers (event_id)"""
    )
    op.execute(
        """CREATE INDEX ix_event_organizers_membership_id ON event_organizers (membership_id)"""
    )
    op.execute(
        """CREATE UNIQUE INDEX one_active_assignment ON event_organizers (event_id, membership_id) WHERE revoked_at IS NULL"""
    )
    op.execute("""CREATE TABLE event_schedules (
    event_id UUID NOT NULL,
    venue_id UUID,
    title VARCHAR NOT NULL,
    description VARCHAR,
    schedule_type VARCHAR NOT NULL,
    meeting_url VARCHAR,
    capacity INTEGER,
    start_at TIMESTAMP WITH TIME ZONE NOT NULL,
    end_at TIMESTAMP WITH TIME ZONE NOT NULL,
    exclusive_venue_use BOOLEAN NOT NULL,
    display_order INTEGER NOT NULL,
    status VARCHAR NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK (end_at>start_at AND capacity>0 AND display_order>=0 AND btrim(title)<>''),
    CHECK (status IN ('active','cancelled') AND ((schedule_type='online' AND venue_id IS NULL AND NOT exclusive_venue_use) OR (schedule_type IN ('physical','hybrid') AND venue_id IS NOT NULL))),
    CONSTRAINT exclusive_booking EXCLUDE USING gist (venue_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (exclusive_venue_use AND status='active'),
    FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE CASCADE,
    FOREIGN KEY(venue_id) REFERENCES venues (id)
)""")
    op.execute("""CREATE INDEX agenda ON event_schedules (event_id, start_at)""")
    op.execute(
        """CREATE INDEX ix_event_schedules_venue_id ON event_schedules (venue_id)"""
    )

    op.execute("""CREATE FUNCTION release_slots() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      UPDATE event_schedules SET status='cancelled',updated_at=now() WHERE event_id=NEW.id AND status='active';
      RETURN NEW;
    END $$""")
    op.execute("""CREATE TRIGGER release_slots AFTER UPDATE OF status ON events
        FOR EACH ROW WHEN (NEW.status='cancelled') EXECUTE FUNCTION release_slots()""")


def downgrade():
    op.execute("DROP TRIGGER release_slots ON events")
    op.execute("DROP FUNCTION release_slots()")
    op.drop_table("event_schedules")
    op.drop_table("event_organizers")
