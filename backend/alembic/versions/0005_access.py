from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade():
    op.execute("""CREATE TABLE event_eligibility (
    event_id UUID NOT NULL,
    criteria JSONB NOT NULL,
    restricted BOOLEAN NOT NULL,
    PRIMARY KEY (event_id),
    CHECK (jsonb_typeof(criteria)='object'),
    FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE CASCADE
)""")
    op.execute("""CREATE TABLE event_allowed_institutions (
    event_id UUID NOT NULL,
    institution_id UUID NOT NULL,
    PRIMARY KEY (event_id, institution_id),
    FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE CASCADE,
    FOREIGN KEY(institution_id) REFERENCES institutions (id)
)""")
    op.execute(
        """CREATE INDEX ix_event_allowed_institutions_institution_id ON event_allowed_institutions (institution_id)"""
    )
    op.execute("""CREATE TABLE event_invitations (
    event_id UUID NOT NULL,
    invited_by UUID NOT NULL,
    invited_user_id UUID NOT NULL,
    token_hash VARCHAR NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    accepted_at TIMESTAMP WITH TIME ZONE,
    revoked_at TIMESTAMP WITH TIME ZONE,
    id UUID NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CHECK (length(token_hash)=64 AND expires_at>created_at AND (accepted_at IS NULL OR (accepted_at>=created_at AND accepted_at<expires_at)) AND (revoked_at IS NULL OR revoked_at>=coalesce(accepted_at,created_at))),
    FOREIGN KEY(event_id) REFERENCES events (id) ON DELETE CASCADE,
    FOREIGN KEY(invited_by) REFERENCES users (id),
    FOREIGN KEY(invited_user_id) REFERENCES users (id),
    UNIQUE (token_hash)
)""")
    op.execute(
        """CREATE INDEX ix_event_invitations_invited_user_id ON event_invitations (invited_user_id)"""
    )
    op.execute(
        """CREATE UNIQUE INDEX one_invitation ON event_invitations (event_id, invited_user_id) WHERE revoked_at IS NULL"""
    )


def downgrade():
    op.drop_table("event_invitations")
    op.drop_table("event_allowed_institutions")
    op.drop_table("event_eligibility")
