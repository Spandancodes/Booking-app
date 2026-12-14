"""Review attempts survive revisions. One open attempt per event."""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.execute("""CREATE TABLE event_approval_requests (
        id UUID PRIMARY KEY,
        event_id UUID NOT NULL REFERENCES events(id),
        requested_by UUID NOT NULL REFERENCES users(id),
        reviewed_by UUID REFERENCES users(id),
        event_version INTEGER NOT NULL CHECK (event_version > 0),
        content_hash VARCHAR(64) NOT NULL,
        status VARCHAR(12) NOT NULL DEFAULT 'pending',
        remarks VARCHAR(2000),
        rejection_reason VARCHAR(2000),
        submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        reviewed_at TIMESTAMPTZ,
        UNIQUE(event_id, event_version),
        CHECK (requested_by <> reviewed_by),
        CHECK ((status='pending' AND reviewed_at IS NULL AND reviewed_by IS NULL)
            OR (status IN ('approved','rejected') AND reviewed_at IS NOT NULL AND reviewed_by IS NOT NULL)),
        CHECK ((status='rejected' AND rejection_reason IS NOT NULL AND btrim(rejection_reason)<>'')
            OR (status<>'rejected' AND rejection_reason IS NULL))
    )""")
    op.execute("""CREATE UNIQUE INDEX uq_pending_event_review
        ON event_approval_requests(event_id) WHERE status='pending'""")


def downgrade():
    op.drop_table("event_approval_requests")
