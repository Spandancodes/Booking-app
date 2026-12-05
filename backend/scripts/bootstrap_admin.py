import asyncio,getpass
from sqlalchemy import select
from app.db.session import Session
from app.db.models import User,Role,PlatformUserRole
from app.core.config import settings
from app.core.security import hasher,now
from app.modules.auth.schemas import Register
async def main():
    if settings().app_env!="development": raise RuntimeError("Development-only bootstrap")
    email=input("Administrator email: ").strip().lower()
    password=getpass.getpass("Unique administrator password: ")
    body=Register(email=email,password=password,first_name="Platform",last_name="Administrator")
    async with Session.begin() as db:
        user=await db.scalar(select(User).where(User.email==email))
        if user: raise RuntimeError("Use a new email for bootstrap")
        user=User(email=email,first_name=body.first_name,last_name=body.last_name,password_hash=hasher.hash(password),email_verified_at=now())
        db.add(user)
        await db.flush()
        role=await db.scalar(select(Role).where(Role.name=="platform_admin"))
        if not role: raise RuntimeError("Run seed first")
        db.add(PlatformUserRole(user_id=user.id,role_id=role.id))
if __name__=="__main__": asyncio.run(main())
