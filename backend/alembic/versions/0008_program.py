from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade():
    op.execute(
        "ALTER TABLE events ADD COLUMN program_config JSONB NOT NULL DEFAULT '{}'"
    )
    op.create_unique_constraint(
        "uq_event_schedule", "event_schedules", ["event_id", "id"]
    )
    op.execute("""CREATE TABLE event_artists (
    event_id UUID NOT NULL,
    artist_id UUID NOT NULL,
    assigned_by UUID NOT NULL,
    billing_role VARCHAR NOT NULL,
    billing_order INTEGER NOT NULL,
    announcement_status VARCHAR NOT NULL,
    snapshot JSONB NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (event_id, artist_id),
    UNIQUE (event_id, id),
    CHECK (billing_order>=0 AND billing_role IN ('headliner','support','opening','guest','resident','host','emcee','other') AND announcement_status IN ('draft','confirmed','announced','withdrawn')),
    FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE CASCADE,
    FOREIGN KEY(artist_id) REFERENCES artists (id),
    FOREIGN KEY(assigned_by) REFERENCES users (id)
)""")
    op.execute(
        """CREATE INDEX ix_event_artists_artist_id ON event_artists (artist_id)"""
    )
    op.execute("""CREATE TABLE stages (
    event_id UUID NOT NULL,
    venue_id UUID NOT NULL,
    name VARCHAR NOT NULL,
    capacity INTEGER,
    display_order INTEGER NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (event_id, name),
    UNIQUE (event_id, id),
    CHECK (display_order>=0 AND capacity>0 AND btrim(name)<>''),
    FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE CASCADE,
    FOREIGN KEY(venue_id) REFERENCES venues (id)
)""")
    op.execute("""CREATE INDEX ix_stages_venue_id ON stages (venue_id)""")
    op.execute("""CREATE TABLE artist_performances (
    event_id UUID NOT NULL,
    event_artist_id UUID NOT NULL,
    schedule_id UUID NOT NULL,
    stage_id UUID,
    performance_type VARCHAR NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (schedule_id, event_artist_id),
    FOREIGN KEY(event_id, stage_id) REFERENCES stages (event_id, id),
    FOREIGN KEY(event_id, event_artist_id) REFERENCES event_artists (event_id, id) ON DELETE CASCADE,
    FOREIGN KEY(event_id, schedule_id) REFERENCES event_schedules (event_id, id) ON DELETE CASCADE,
    CHECK (performance_type IN ('dj_set','live','opening','guest','collaboration','other'))
)""")
    op.execute(
        """CREATE INDEX performer_slots ON artist_performances (event_id, event_artist_id)"""
    )
    op.execute("""CREATE INDEX stage_slots ON artist_performances (stage_id)""")


def downgrade():
    op.drop_table("artist_performances")
    op.drop_table("stages")
    op.drop_table("event_artists")
    op.drop_constraint("uq_event_schedule", "event_schedules")
    op.drop_column("events", "program_config")
