"""Only event text is indexed. Approved relations are resolved at read time."""

import sqlalchemy as sa

from alembic import op

revision = "0009"
down_revision = "0008"
edges = {
    "saved_events": "events",
    "artist_followers": "artists",
    "institution_followers": "institutions",
}
live = "status='published' AND visibility='public' AND (program_config->>'audience') IS DISTINCT FROM 'adult_only'"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute(
        """CREATE INDEX discovery_words ON events USING gin ((
    setweight(to_tsvector('simple',title),'A') ||
    setweight(to_tsvector('simple',coalesce(short_description,'')),'C') ||
    setweight(to_tsvector('simple',coalesce(description,'')),'D'))) WHERE """
        + live
    )
    op.execute(
        "CREATE INDEX discovery_title ON events USING gin (title gin_trgm_ops) WHERE "
        + live
    )
    op.execute("""CREATE TABLE user_interests (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      target_id uuid REFERENCES categories(id) ON DELETE CASCADE,
      topic varchar(30), created_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE(user_id,target_id), UNIQUE(user_id,topic),
      CHECK (num_nonnulls(target_id,topic)=1 AND (topic IS NULL OR topic IN ('Robotics','Football','Cricket','Basketball','Innovation','EDM','Techno')))
    )""")
    op.create_index("ix_user_interests_target_id", "user_interests", ["target_id"])
    for name, target in edges.items():
        op.create_table(
            name,
            sa.Column(
                "user_id",
                sa.UUID(),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column(
                "target_id",
                sa.UUID(),
                sa.ForeignKey(target + ".id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
        op.create_index("ix_" + name + "_target", name, ["target_id", "created_at"])


def downgrade():
    op.drop_table("user_interests")
    for name in edges:
        op.drop_table(name)
    op.drop_index("discovery_title", table_name="events")
    op.drop_index("discovery_words", table_name="events")
    # pg_trgm may be shared by other applications.
