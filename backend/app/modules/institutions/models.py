import uuid
from sqlalchemy import String, Text, ForeignKey, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base
from app.db.mixins import Entity
class Institution(Entity, Base):
    __tablename__ = "institutions"
    name: Mapped[str] = mapped_column(String(160))
    slug: Mapped[str] = mapped_column(String(180), unique=True)
    institution_type: Mapped[str] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(String(254))
    phone: Mapped[str | None] = mapped_column(String(30))
    website_url: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str | None] = mapped_column(String(100))
    postal_code: Mapped[str | None] = mapped_column(String(20))
    verification_status: Mapped[str] = mapped_column(String(20), default="pending")
    __table_args__ = (CheckConstraint("institution_type IN ('school','college','university')"), CheckConstraint("verification_status IN ('pending','approved','rejected')"))
class Membership(Entity, Base):
    __tablename__ = "institution_memberships"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    institution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutions.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    __table_args__ = (UniqueConstraint("user_id", "institution_id"), CheckConstraint("status IN ('pending','active','rejected','revoked')"))
class VerificationRequest(Entity, Base):
    __tablename__ = "verification_requests"
    institution_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institutions.id"), unique=True)
    requested_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    __table_args__ = (CheckConstraint("status IN ('pending','approved','rejected')"),)
