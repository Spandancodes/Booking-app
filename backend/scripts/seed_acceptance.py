"""Fictional credentials ONLY for the isolated test stack; never a public bootstrap."""
import asyncio
from sqlalchemy import select
from app.core.config import settings
from app.core.testing import require_test_database
from app.core.security import hasher, now
from app.db.session import Session
from app.db.models import User, Institution, Membership, MembershipRole, Role, Venue

async def main():
    config=settings()
    if config.app_env != "test": raise RuntimeError("Acceptance seed requires APP_ENV=test")
    require_test_database(config.database_url)
    async with Session.begin() as db:
        async def host(name,slug):
            school=await db.scalar(select(Institution).where(Institution.slug==slug))
            if not school:
                school=Institution(name=name,slug=slug,institution_type="college",verification_status="approved")
                db.add(school)
                await db.flush()
                db.add(Venue(institution_id=school.id,name="Assembly Hall",capacity=300))
            return school

        college=await host("Acceptance College","acceptance-college")
        other=await host("Partner College","partner-college")
        for name,school,role_name in [
            ("curator",college,"platform_admin"),
            ("reviewer",college,"institution_admin"),
            ("producer",college,"organizer"),
            ("visitor",college,"student"),
            ("partner",other,"institution_admin"),
        ]:
            email=f"{name}@example.org"
            if await db.scalar(select(User.id).where(User.email==email)):
                continue
            user=User(first_name="Fictional",last_name=name.title(),email=email,
                      password_hash=hasher.hash(f"acceptance-{name}-123"),email_verified_at=now())
            db.add(user)
            await db.flush()
            if name=="curator":
                from app.db.models import PlatformUserRole
                db.add(PlatformUserRole(user_id=user.id,role_id=await db.scalar(select(Role.id).where(Role.name==role_name))))
                continue
            member=Membership(user_id=user.id,institution_id=school.id,status="active")
            db.add(member)
            await db.flush()
            role=await db.scalar(select(Role).where(Role.name==role_name))
            db.add(MembershipRole(membership_id=member.id,role_id=role.id))

if __name__=="__main__": asyncio.run(main())
