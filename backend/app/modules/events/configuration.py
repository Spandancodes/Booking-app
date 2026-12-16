from sqlalchemy import UniqueConstraint
from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, func, text
from sqlalchemy.dialects.postgresql import JSONB, ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import Entity


class Assignment(Entity, Base):
    __tablename__ = "event_organizers"
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), index=True
    )
    membership_id: Mapped[UUID] = mapped_column(
        ForeignKey("institution_memberships.id"), index=True
    )
    assigned_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    organizer_role: Mapped[str]
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("organizer_role IN ('lead','coordinator','schedule','media')"),
        Index(
            "one_active_assignment",
            "event_id",
            "membership_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )


class Schedule(Entity, Base):
    __tablename__ = "event_schedules"
    event_id: Mapped[UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    venue_id: Mapped[UUID | None] = mapped_column(ForeignKey("venues.id"), index=True)
    title: Mapped[str]
    description: Mapped[str | None]
    schedule_type: Mapped[str]
    meeting_url: Mapped[str | None]
    capacity: Mapped[int | None]
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    exclusive_venue_use: Mapped[bool]
    display_order: Mapped[int]
    status: Mapped[str]
    __table_args__ = (
        UniqueConstraint("event_id","id",name="uq_event_schedule"),
        Index("agenda", "event_id", "start_at"),
        CheckConstraint(
            "end_at>start_at AND capacity>0 AND display_order>=0 AND btrim(title)<>''"
        ),
        CheckConstraint(
            "status IN ('active','cancelled') AND ((schedule_type='online' AND venue_id IS NULL AND NOT exclusive_venue_use) OR (schedule_type IN ('physical','hybrid') AND venue_id IS NOT NULL))"
        ),
        ExcludeConstraint(
            ("venue_id", "="),
            (func.tstzrange(start_at, end_at, "[)"), "&&"),
            where=text("exclusive_venue_use AND status='active'"),
            name="exclusive_booking",
        ),
    )


class Eligibility(Base):
    __tablename__ = "event_eligibility"
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    criteria: Mapped[dict] = mapped_column(JSONB, default=dict)
    restricted: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (CheckConstraint("jsonb_typeof(criteria)='object'"),)


class Allowed(Base):
    __tablename__ = "event_allowed_institutions"
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    institution_id: Mapped[UUID] = mapped_column(
        ForeignKey("institutions.id"), primary_key=True, index=True
    )


class Invitation(Entity, Base):
    __tablename__ = "event_invitations"
    event_id: Mapped[UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    invited_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    invited_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(
            "length(token_hash)=64 AND expires_at>created_at AND (accepted_at IS NULL OR (accepted_at>=created_at AND accepted_at<expires_at)) AND (revoked_at IS NULL OR revoked_at>=coalesce(accepted_at,created_at))"
        ),
        Index(
            "one_invitation",
            "event_id",
            "invited_user_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )


class Media(Entity, Base):
    __tablename__ = "event_media"
    event_id: Mapped[UUID] = mapped_column(ForeignKey("events.id", ondelete="RESTRICT"))
    uploaded_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    storage_key: Mapped[str] = mapped_column(unique=True)
    media_type: Mapped[str]
    content_type: Mapped[str]
    checksum: Mapped[str]
    size_bytes: Mapped[int]
    display_order: Mapped[int]
    __table_args__ = (
        Index("media_order", "event_id", "display_order"),
        CheckConstraint(
            "media_type IN ('poster','banner','gallery','brochure') AND size_bytes BETWEEN 1 AND 5242880 AND display_order>=0 AND checksum ~ '^[a-f0-9]{64}$' AND storage_key ~ '^[a-f0-9]{32}$'"
        ),
    )
