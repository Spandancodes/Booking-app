import asyncio,secrets
from sqlalchemy import select
from app.db.session import Session
from app.db.models import Role,Permission,RolePermission,Institution,User,Membership,MembershipRole
from app.core.config import settings
from app.core.security import hasher,now
async def seed():
    if settings().app_env!="development": raise RuntimeError("Development only")
    async with Session.begin() as db:
        for name in ["student","organizer","faculty","institution_admin","platform_admin","volunteer"]:
            if not await db.scalar(select(Role).where(Role.name==name)): db.add(Role(name=name))
        for name in ["members.manage","institution.manage"]:
            if not await db.scalar(select(Permission).where(Permission.name==name)): db.add(Permission(name=name))
        await db.flush()
        admin=await db.scalar(select(Role).where(Role.name=="institution_admin"))
        for p in (await db.scalars(select(Permission))).all():
            if not await db.get(RolePermission,(admin.id,p.id)): db.add(RolePermission(role_id=admin.id,permission_id=p.id))
        for index,(name,kind) in enumerate([("Maple School","school"),("River School","school"),("Cedar College","college"),("Hill College","college")]):
            slug=name.lower().replace(" ","-")
            institution=await db.scalar(select(Institution).where(Institution.slug==slug))
            if not institution:
                institution=Institution(name=name,slug=slug,institution_type=kind,verification_status="approved")
                db.add(institution)
                await db.flush()
            for role_name in ["student","faculty","institution_admin"]:
                email=f"{role_name}.{index}@example.org"
                user=await db.scalar(select(User).where(User.email==email))
                if not user:
                    user=User(first_name="Fictional",last_name=role_name,email=email,password_hash=hasher.hash(secrets.token_urlsafe(32)),email_verified_at=now())
                    db.add(user)
                    await db.flush()
                    membership=Membership(user_id=user.id,institution_id=institution.id,status="pending" if role_name=="student" and index%2 else "active")
                    db.add(membership)
                    await db.flush()
                    role=await db.scalar(select(Role).where(Role.name==role_name))
                    db.add(MembershipRole(membership_id=membership.id,role_id=role.id))
if __name__=="__main__": asyncio.run(seed())
