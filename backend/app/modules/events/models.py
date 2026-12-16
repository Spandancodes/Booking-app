from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import Entity


class Category(Entity, Base):
    __tablename__ = "categories"
    name: Mapped[str] = mapped_column(String(120), unique=True)
    slug: Mapped[str] = mapped_column(String(180), unique=True)
    parent_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("categories.id"), index=True
    )
    __table_args__ = (
        CheckConstraint("btrim(name) <> '' AND slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'"),
        CheckConstraint("id <> parent_id"),
    )


class Venue(Entity, Base):
    __tablename__ = "venues"
    institution_id: Mapped[UUID] = mapped_column(ForeignKey("institutions.id"))
    name: Mapped[str] = mapped_column(String(160))
    address: Mapped[str | None] = mapped_column(String(500))
    latitude: Mapped[float | None]
    longitude: Mapped[float | None]
    capacity: Mapped[int | None]
    __table_args__ = (
        UniqueConstraint("institution_id", "id"),
        UniqueConstraint("institution_id", "name"),
        CheckConstraint("btrim(name) <> '' AND capacity > 0"),
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)"),
        CheckConstraint(
            "latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180"
        ),
    )


class Event(Entity, Base):
    program_config: Mapped[dict] = mapped_column(JSONB, server_default="{}")
    __tablename__ = "events"
    institution_id: Mapped[UUID] = mapped_column(ForeignKey("institutions.id"))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    parent_event_id: Mapped[UUID | None]
    venue_id: Mapped[UUID | None]
    title: Mapped[str] = mapped_column(String(180))
    slug: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text)
    short_description: Mapped[str | None] = mapped_column(String(300))
    rules: Mapped[str | None] = mapped_column(Text)
    event_format: Mapped[str] = mapped_column(String(16), server_default="physical")
    visibility: Mapped[str] = mapped_column(String(24), server_default="private")
    status: Mapped[str] = mapped_column(String(24), server_default="draft")
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    registration_opens_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    registration_closes_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    capacity: Mapped[int | None]
    minimum_age: Mapped[int | None]
    maximum_age: Mapped[int | None]
    registration_mode: Mapped[str] = mapped_column(
        String(16), server_default="individual"
    )
    minimum_team_size: Mapped[int | None]
    maximum_team_size: Mapped[int | None]
    guardian_consent_required: Mapped[bool] = mapped_column(
        server_default=text("false")
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(server_default=text("1"))
    __table_args__ = (
        UniqueConstraint("institution_id", "slug"),
        UniqueConstraint("institution_id", "id"),
        ForeignKeyConstraint(
            ["institution_id", "venue_id"], ["venues.institution_id", "venues.id"]
        ),
        ForeignKeyConstraint(
            ["institution_id", "parent_event_id"],
            ["events.institution_id", "events.id"],
        ),
        CheckConstraint("parent_event_id <> id AND version > 0"),
        CheckConstraint("btrim(title) <> '' AND slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'"),
        CheckConstraint(
            "event_format IN ('physical','online','hybrid') AND (event_format <> 'online' OR venue_id IS NULL)"
        ),
        CheckConstraint(
            "visibility IN ('public','institution_only','private','invitation_only')"
        ),
        CheckConstraint(
            "status IN ('draft','pending_approval','approved','rejected','published','cancelled','completed')"
        ),
        CheckConstraint(
            "status NOT IN ('published','completed') OR published_at IS NOT NULL"
        ),
        CheckConstraint(
            "(status = 'cancelled') = (cancelled_at IS NOT NULL) AND (status = 'cancelled') = (cancellation_reason IS NOT NULL) AND btrim(cancellation_reason) <> ''"
        ),
        CheckConstraint("start_at < end_at AND capacity > 0"),
        CheckConstraint(
            "registration_opens_at IS NULL OR (registration_closes_at IS NOT NULL AND registration_opens_at < registration_closes_at)"
        ),
        CheckConstraint("registration_closes_at <= start_at"),
        CheckConstraint(
            "minimum_age BETWEEN 0 AND 120 AND maximum_age BETWEEN 0 AND 120 AND minimum_age <= maximum_age"
        ),
        CheckConstraint("""(registration_mode = 'individual' AND minimum_team_size IS NULL AND maximum_team_size IS NULL)
          OR (registration_mode = 'team' AND minimum_team_size IS NOT NULL AND maximum_team_size IS NOT NULL
          AND minimum_team_size >= 2 AND maximum_team_size >= minimum_team_size AND (capacity IS NULL OR maximum_team_size <= capacity))"""),
        Index("ix_events_host_start", "institution_id", "start_at", "id"),
        Index("ix_events_owner_start", "created_by", "start_at", "id"),
        Index("ix_events_status_start", "status", "start_at", "id"),
        Index("ix_events_parent", "parent_event_id"),
        Index("ix_events_venue", "venue_id"),
    )


class EventCategory(Base):
    __tablename__ = "event_categories"
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    category_id: Mapped[UUID] = mapped_column(
        ForeignKey("categories.id"), primary_key=True
    )
    __table_args__ = (Index("ix_event_categories_reverse", "category_id", "event_id"),)


class ApprovalRequest(Base):
    __tablename__ = "event_approval_requests"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(ForeignKey("events.id"))
    requested_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    reviewed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    event_version: Mapped[int] = mapped_column(CheckConstraint("event_version > 0"))
    content_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(12), server_default="pending")
    remarks: Mapped[str | None] = mapped_column(String(2000))
    rejection_reason: Mapped[str | None] = mapped_column(String(2000))
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("event_id", "event_version"),
        Index(
            "uq_pending_event_review",
            "event_id",
            unique=True,
            postgresql_where=text("status='pending'"),
        ),
        CheckConstraint("requested_by <> reviewed_by"),
        CheckConstraint("""(status='pending' AND reviewed_at IS NULL AND reviewed_by IS NULL)
            OR (status IN ('approved','rejected') AND reviewed_at IS NOT NULL AND reviewed_by IS NOT NULL)"""),
        CheckConstraint("""(status='rejected' AND rejection_reason IS NOT NULL AND btrim(rejection_reason)<>'')
            OR (status<>'rejected' AND rejection_reason IS NULL)"""),
    )
