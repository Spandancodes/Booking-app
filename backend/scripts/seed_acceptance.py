"""Fictional credentials ONLY for the isolated test stack; never a public bootstrap."""
import asyncio
from sqlalchemy import select
from app.core.config import settings
from app.core.testing import require_test_database
from app.core.security import hasher, now
from app.db.session import Session
from app.db.models import User, Institution, Membership, MembershipRole, Role

async def main():
    config=settings()
    if config.app_env != "test": raise RuntimeError("Acceptance seed requires APP_ENV=test")
    require_test_database(config.database_url)
    async with Session.begin() as db:
        user=await db.scalar(select(User).where(User.email=="reviewer@example.org"))
        if user: return
        user=User(first_name="Fictional",last_name="Reviewer",email="reviewer@example.org",password_hash=hasher.hash("acceptance-reviewer-123"),email_verified_at=now())
        school=Institution(name="Acceptance College",slug="acceptance-college",institution_type="college",verification_status="approved")
        db.add_all([user,school]); await db.flush()
        member=Membership(user_id=user.id,institution_id=school.id,status="active")
        db.add(member); await db.flush()
        role=await db.scalar(select(Role).where(Role.name=="institution_admin"))
        db.add(MembershipRole(membership_id=member.id,role_id=role.id))
if __name__=="__main__": asyncio.run(main())
