"""Private preferences without activity telemetry."""

from sqlalchemy import (
    UUID,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Table,
    UniqueConstraint,
    func,
    text,
)

from app.db.base import Base
from app.modules.events.models import Event


def edge(name, target):
    return Table(
        name,
        Base.metadata,
        Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        Column(
            "target_id",
            ForeignKey(target + ".id", ondelete="CASCADE"),
            primary_key=True,
        ),
        Column(
            "created_at",
            DateTime(timezone=True),
            nullable=False,
            server_default=func.now(),
        ),
        Index("ix_" + name + "_target", "target_id", "created_at"),
    )


saved = edge("saved_events", "events")
interests = Table(
    "user_interests",
    Base.metadata,
    Column("id", UUID, primary_key=True, server_default=func.gen_random_uuid()),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("target_id", ForeignKey("categories.id", ondelete="CASCADE"), index=True),
    Column("topic", String(30)),
    Column(
        "created_at", DateTime(timezone=True), nullable=False, server_default=func.now()
    ),
    UniqueConstraint("user_id", "target_id"),
    UniqueConstraint("user_id", "topic"),
    CheckConstraint(
        "num_nonnulls(target_id,topic)=1 AND (topic IS NULL OR topic IN ('Robotics','Football','Cricket','Basketball','Innovation','EDM','Techno'))"
    ),
)
artists = edge("artist_followers", "artists")
hosts = edge("institution_followers", "institutions")

# SQLAlchemy reflects individual index expressions via pg_get_indexdef(..., true).
# PostgreSQL groups the first two vectors before concatenating the third.
VECTOR = (
    "(setweight(to_tsvector('simple',title),'A') || "
    "setweight(to_tsvector('simple',coalesce(short_description,'')),'C')) || "
    "setweight(to_tsvector('simple',coalesce(description,'')),'D')"
)
LIVE = "status='published' AND visibility='public' AND (program_config->>'audience') IS DISTINCT FROM 'adult_only'"
Index(
    "discovery_words",
    text("(" + VECTOR + ")"),
    postgresql_using="gin",
    postgresql_where=text(LIVE),
    _table=Event.__table__,
)
Index(
    "discovery_title",
    Event.title,
    postgresql_using="gin",
    postgresql_ops={"title": "gin_trgm_ops"},
    postgresql_where=text(LIVE),
)
