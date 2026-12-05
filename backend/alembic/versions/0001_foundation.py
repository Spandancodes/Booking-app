from alembic import op
from sqlalchemy.orm import DeclarativeBase
class Base(DeclarativeBase):
    pass
import uuid
from datetime import datetime
from sqlalchemy import DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
class Entity:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

import uuid
from datetime import date, datetime
from sqlalchemy import String, Text, DateTime, ForeignKey, UniqueConstraint, CheckConstraint, Index, func
from sqlalchemy.orm import Mapped, mapped_column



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

import uuid
from sqlalchemy import String, Text, ForeignKey, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column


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

import uuid
from sqlalchemy import String, ForeignKey, UniqueConstraint, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column


class Role(Entity, Base):
    __tablename__ = "roles"
    name: Mapped[str] = mapped_column(String(40), unique=True)
    __table_args__ = (CheckConstraint("name IN ('student','organizer','faculty','institution_admin','platform_admin','volunteer')"),)
class Permission(Entity, Base):
    __tablename__ = "permissions"
    name: Mapped[str] = mapped_column(String(80), unique=True)
class RolePermission(Base):
    __tablename__ = "role_permissions"
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"), primary_key=True)
    permission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("permissions.id"), primary_key=True)
class MembershipRole(Base):
    __tablename__ = "membership_roles"
    membership_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("institution_memberships.id"), primary_key=True)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"), primary_key=True)
class PlatformUserRole(Base):
    __tablename__ = "platform_user_roles"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"), primary_key=True)

import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column


class AuthIdentity(Entity, Base):
    __tablename__ = "auth_identities"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    provider: Mapped[str] = mapped_column(String(30))
    subject: Mapped[str] = mapped_column(String(254))
    __table_args__ = (UniqueConstraint("provider","subject"),)
class TokenFields(Entity):
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
class RefreshToken(TokenFields, Base):
    __tablename__ = "refresh_tokens"
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
class EmailVerificationToken(TokenFields, Base):
    __tablename__ = "email_verification_tokens"
class PasswordResetToken(TokenFields, Base):
    __tablename__ = "password_reset_tokens"
class AuditLog(Entity, Base):
    __tablename__ = "audit_logs"
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(100))
    resource_id: Mapped[uuid.UUID | None]

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None
def upgrade():
    Base.metadata.create_all(op.get_bind())
    import uuid
    connection=op.get_bind()
    role_ids={name:uuid.uuid4() for name in ["student","organizer","faculty","institution_admin","platform_admin","volunteer"]}
    for name,id in role_ids.items():
        connection.execute(Role.__table__.insert().values(id=id,name=name))
    for name in ["members.manage","institution.manage"]:
        id=uuid.uuid4()
        connection.execute(Permission.__table__.insert().values(id=id,name=name))
        connection.execute(RolePermission.__table__.insert().values(role_id=role_ids["institution_admin"],permission_id=id))
def downgrade():
    Base.metadata.drop_all(op.get_bind())
