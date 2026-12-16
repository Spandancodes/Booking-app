from uuid import UUID
from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base
from app.db.mixins import Entity


class Artist(Entity, Base):
    __tablename__ = "artists"
    name: Mapped[str]
    slug: Mapped[str] = mapped_column(unique=True)
    artist_type: Mapped[str]
    biography: Mapped[str]
    institution_id: Mapped[UUID] = mapped_column(
        ForeignKey("institutions.id"), index=True
    )
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str]
    version: Mapped[int]
    storage_key: Mapped[str | None] = mapped_column(unique=True)
    checksum: Mapped[str | None]
    content_type: Mapped[str | None]
    __table_args__ = (
        CheckConstraint(
            "status in ('pending','verified','rejected','archived') and version>0 and btrim(name)<>''"
        ),
        UniqueConstraint("institution_id","created_by","name","artist_type",name="uq_artist_submission"),
        Index("artist_search", "status", "artist_type", "name"),
    )


class Genre(Entity, Base):
    __tablename__ = "genres"
    name: Mapped[str] = mapped_column(unique=True)
    slug: Mapped[str] = mapped_column(unique=True)
    parent_genre_id: Mapped[UUID | None] = mapped_column(ForeignKey("genres.id"))
    active: Mapped[bool]
    version: Mapped[int]
    __table_args__ = (CheckConstraint("version>0 AND parent_genre_id<>id"),)


class ArtistGenre(Base):
    __tablename__ = "artist_genres"
    artist_id: Mapped[UUID] = mapped_column(ForeignKey("artists.id"), primary_key=True)
    genre_id: Mapped[UUID] = mapped_column(
        ForeignKey("genres.id"), primary_key=True, index=True
    )


from sqlalchemy import ForeignKeyConstraint
from sqlalchemy.dialects.postgresql import JSONB


class Billing(Entity, Base):
    __tablename__ = "event_artists"
    event_id: Mapped[UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    artist_id: Mapped[UUID] = mapped_column(ForeignKey("artists.id"), index=True)
    assigned_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    billing_role: Mapped[str]
    billing_order: Mapped[int]
    announcement_status: Mapped[str]
    snapshot: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (
        UniqueConstraint("event_id", "artist_id"),
        UniqueConstraint("event_id", "id"),
        CheckConstraint(
            "billing_order>=0 AND billing_role IN ('headliner','support','opening','guest','resident','host','emcee','other') AND announcement_status IN ('draft','confirmed','announced','withdrawn')"
        ),
    )


class Stage(Entity, Base):
    __tablename__ = "stages"
    event_id: Mapped[UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    venue_id: Mapped[UUID] = mapped_column(ForeignKey("venues.id"), index=True)
    name: Mapped[str]
    capacity: Mapped[int | None]
    display_order: Mapped[int]
    __table_args__ = (
        UniqueConstraint("event_id", "name"),
        UniqueConstraint("event_id", "id"),
        CheckConstraint("display_order>=0 AND capacity>0 AND btrim(name)<>''"),
    )


class Performance(Entity, Base):
    __tablename__ = "artist_performances"
    event_id: Mapped[UUID]
    event_artist_id: Mapped[UUID]
    schedule_id: Mapped[UUID]
    stage_id: Mapped[UUID | None]
    performance_type: Mapped[str]
    __table_args__ = (
        UniqueConstraint("schedule_id", "event_artist_id"),
        Index("stage_slots", "stage_id"),
        Index("performer_slots", "event_id", "event_artist_id"),
        ForeignKeyConstraint(
            ["event_id", "stage_id"], ["stages.event_id", "stages.id"]
        ),
        ForeignKeyConstraint(
            ["event_id", "event_artist_id"],
            ["event_artists.event_id", "event_artists.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["event_id", "schedule_id"],
            ["event_schedules.event_id", "event_schedules.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "performance_type IN ('dj_set','live','opening','guest','collaboration','other')"
        ),
    )
