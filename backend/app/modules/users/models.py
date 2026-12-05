import uuid
from datetime import date, datetime
from sqlalchemy import String, Text, DateTime, ForeignKey, UniqueConstraint, CheckConstraint, Index, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base
from app.db.mixins import Entity

class User(Entity, Base):
    __tablename__ = "users"
    first_name: Mapped[str] = mapped_column(String(80))
    last_name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    phone: Mapped[str | None] = mapped_column(String(30))
    password_hash: Mapped[str | None] = mapped_column(Text)
    date_of_birth: Mapped[date | None]
    avatar_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="active")
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("status IN ('active','deactivated','suspended')"), CheckConstraint("email = lower(trim(email))"), Index("uq_users_email_lower",func.lower(email),unique=True))

class StudentProfile(Entity, Base):
    __tablename__ = "student_profiles"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    education_level: Mapped[str | None] = mapped_column(String(80))
    # Private by design; no public profile endpoint.

class StudentEnrollment(Entity, Base):
    __tablename__ = "student_enrollments"
    membership_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institution_memberships.id"), unique=True)
    student_number: Mapped[str | None] = mapped_column(String(80))
    grade: Mapped[str | None] = mapped_column(String(80))
    section: Mapped[str | None] = mapped_column(String(80))
    department: Mapped[str | None] = mapped_column(String(120))
    course: Mapped[str | None] = mapped_column(String(120))
    academic_year: Mapped[str | None] = mapped_column(String(30))
    graduation_year: Mapped[int | None]
