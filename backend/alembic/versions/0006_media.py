from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade():
    op.execute("""CREATE TABLE event_media (
    event_id UUID NOT NULL,
    uploaded_by UUID NOT NULL,
    storage_key VARCHAR NOT NULL,
    media_type VARCHAR NOT NULL,
    content_type VARCHAR NOT NULL,
    checksum VARCHAR NOT NULL,
    size_bytes INTEGER NOT NULL,
    display_order INTEGER NOT NULL,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK (media_type IN ('poster','banner','gallery','brochure') AND size_bytes BETWEEN 1 AND 5242880 AND display_order>=0 AND checksum ~ '^[a-f0-9]{64}$' AND storage_key ~ '^[a-f0-9]{32}$'),
    FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE RESTRICT,
    FOREIGN KEY(uploaded_by) REFERENCES users (id),
    UNIQUE (storage_key)
)""")
    op.execute("""CREATE INDEX media_order ON event_media (event_id, display_order)""")


def downgrade():
    op.drop_table("event_media")
