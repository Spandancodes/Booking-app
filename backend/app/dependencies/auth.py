import uuid
import jwt
from fastapi import Depends, Request, HTTPException
from sqlalchemy import select
from app.db.session import session
from app.core.config import settings
from app.core.security import now
from app.db.models import User, RefreshToken, Role, PlatformUserRole, Membership, MembershipRole, RolePermission, Permission
async def current(request: Request, db=Depends(session, scope="function")):
    try:
        claims=jwt.decode(request.cookies.get("access_token", ""), settings().jwt_secret, algorithms=["HS256"], options={"require":["exp","sub","sid","type"]})
        if claims["type"] != "access": raise ValueError()
        token=await db.get(RefreshToken, uuid.UUID(claims["sid"]))
        user=await db.get(User, uuid.UUID(claims["sub"]))
        if not token or token.revoked_at or token.expires_at<=now() or not user or token.user_id!=user.id or user.status!="active": raise ValueError()
        return user
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401,"Authentication required")
async def verified(user=Depends(current)):
    if not user.email_verified_at: raise HTTPException(403,"Verify your email first")
    return user
async def is_platform(db, user):
    return bool(await db.scalar(select(PlatformUserRole.user_id).join(Role).where(PlatformUserRole.user_id==user.id, Role.name=="platform_admin")))
async def platform(user=Depends(verified), db=Depends(session, scope="function")):
    if not await is_platform(db,user): raise HTTPException(403,"Permission denied")
    return user
async def authorize(db, user, institution_id, permission="members.manage"):
    if await is_platform(db,user): return
    allowed=await db.scalar(select(Membership.id).join(MembershipRole,MembershipRole.membership_id==Membership.id).join(RolePermission,RolePermission.role_id==MembershipRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(Membership.user_id==user.id,Membership.institution_id==institution_id,Membership.status=="active",Permission.name==permission))
    if not allowed: raise HTTPException(403,"Permission denied")
